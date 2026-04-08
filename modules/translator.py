"""
Translator Module for FreeDubing
Handles translating transcription segments using LLMs (OpenAI/Gemini).
"""

import os
import json
import time

class Translator:
    def __init__(self, translator_client, model="gpt-4o", log_callback=None, progress_callback=None, cancel_check=None, system_prompt=None, temperature=None):
        self.client = translator_client
        self.model = model
        self.log = log_callback or print
        self.set_progress = progress_callback or (lambda s, p: None)
        self.is_cancelled = cancel_check or (lambda: False)
        
        # User defined settings (or strict defaults if missing)
        self.system_prompt = system_prompt or "You are an AI assistant that translates text to Indonesian accurately, matching the format and line numbers."
        self.temperature = float(temperature) if temperature is not None else 0.3
        
        # Determine if using Gemini native SDK vs OpenAI compatible endpoint
        self.is_gemini = False
        if hasattr(self.client, 'base_url') and 'generativelanguage.googleapis.com' in str(self.client.base_url):
            self.is_gemini = True
            try:
                from google import genai
                self.genai_client = genai.Client(api_key=self.client.api_key)
            except ImportError:
                self.log("  ⚠ google-genai library not found. Will fallback to requests for Gemini.")
                self.genai_client = None

    def _estimate_tokens(self, text: str) -> int:
        """Rough estimation of tokens (avg 4 chars per token)"""
        return len(text) // 4

    def translate_segments(self, segments: list, source_lang: str = "en", target_lang: str = "id") -> list:
        """
        Translate a list of segments: [{'start': float, 'end': float, 'text': str}]
        Batches segments to respect Token limits (Safe limit 180K tokens per request).
        """
        self.log(f"[Translation] Translating {len(segments)} segments from {source_lang.upper()} to {target_lang.upper()}...")
        
        if not segments:
            return []

        MAX_TOKENS_PER_BATCH = 180000  # Safe limit below 200K peak
        MAX_SEGMENTS_PER_BATCH = 20    # Force small groups for concurrency
        batches = []
        current_batch = []
        current_tokens = 0
        
        # Batching logic
        for i, seg in enumerate(segments):
            seg_text = f"[{i}] {seg['text']}"
            est_tokens = self._estimate_tokens(seg_text) + 20 # Add buffer
            
            if (current_tokens + est_tokens > MAX_TOKENS_PER_BATCH or len(current_batch) >= MAX_SEGMENTS_PER_BATCH) and current_batch:
                batches.append(current_batch)
                current_batch = []
                current_tokens = 0
                
            current_batch.append((i, seg))
            current_tokens += est_tokens
            
        if current_batch:
            batches.append(current_batch)
            
        self.log(f"  Split into {len(batches)} batches for API limits.")
        
        final_system_prompt = f"""{self.system_prompt}

You must adhere to the following strict formatting rules.
Translate the following subtitle segments from {source_lang} to {target_lang}.

Input Format:
[0] Original text here
[1] Another original text

Output Format STRICTLY EXACTLY LIKE THIS:
[0] Translated text here
[1] Another translated text

RULES:
1. DO NOT translate the number in brackets.
2. DO NOT combine or split lines. Every input line must have exactly one corresponding output line.
3. DO NOT add conversational filler, markdown formatting, or extra explanations."""
        
        self.log(f"  System Prompt: {self.system_prompt[:50]}... | Temp: {self.temperature}")

        import concurrent.futures

        completed_batches = 0
        
        def _process_batch(batch_idx, batch):
            if self.is_cancelled():
                return None
                
            self.log(f"  Translating batch {batch_idx+1}/{len(batches)} ({len(batch)} segments)...")
            
            prompt_text = "\n".join([f"[{idx}] {seg['text']}" for idx, seg in batch])
            
            retries = 3
            success = False
            translated_text = ""
            
            while retries > 0 and not success:
                try:
                    translated_text = self._call_llm(final_system_prompt, prompt_text)
                    success = True
                except Exception as e:
                    retries -= 1
                    self.log(f"  ⚠ Translation API error on batch {batch_idx+1}: {e}")
                    if retries > 0:
                        self.log(f"  Retrying batch {batch_idx+1} in 3 seconds... ({retries} left)")
                        time.sleep(3)
                    else:
                        raise Exception(f"Failed to translate batch {batch_idx+1} after 3 attempts: {e}")
            
            # Parse output
            output_lines = translated_text.strip().split('\n')
            
            # Map output back to segments
            translation_map = {}
            for line in output_lines:
                line = line.strip()
                if not line:
                    continue
                import re
                match = re.match(r'^\[(\d+)\]\s*(.*)', line)
                if match:
                    idx = int(match.group(1))
                    text = match.group(2).strip()
                    translation_map[idx] = text
            
            batch_result = []
            for idx, original_seg in batch:
                tgt_text = translation_map.get(idx, original_seg['text']) # Fallback to original text if missing
                
                new_seg = {
                    "start": original_seg['start'],
                    "end": original_seg['end'],
                    "original_text": original_seg['text'],
                    "translated_text": tgt_text
                }
                batch_result.append((idx, new_seg))
            
            return batch_result

        # Execute concurrently
        MAX_WORKERS = 5
        self.log(f"  Executing {len(batches)} batches concurrently (max {MAX_WORKERS} threads)...")
        
        all_results = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Submit all batches
            future_to_batch = {executor.submit(_process_batch, i, b): i for i, b in enumerate(batches)}
            
            for future in concurrent.futures.as_completed(future_to_batch):
                if self.is_cancelled():
                    for f in future_to_batch:
                        f.cancel()
                    return []
                    
                batch_idx = future_to_batch[future]
                try:
                    res = future.result()
                    if res is None: # Cancelled inside worker
                        return []
                        
                    all_results.extend(res)
                    completed_batches += 1
                    self.set_progress(f"Translating batch {completed_batches}/{len(batches)}...", 0.4 + (0.1 * completed_batches/len(batches)))
                except Exception as exc:
                    self.log(f"  ✗ Batch {batch_idx+1} generated an exception: {exc}")
                    for f in future_to_batch:
                        f.cancel()
                    raise exc

        # Sort all_results by original sequence index to ensure chronological order
        all_results.sort(key=lambda x: x[0])
        translated_segments = [item[1] for item in all_results]

        self.log(f"  ✓ Translation complete")
        return translated_segments

    def _call_llm(self, system_prompt: str, user_prompt: str) -> str:
        """Call LLM API (OpenAI or Gemini native)"""
        if self.is_gemini and self.genai_client:
            return self._call_gemini(system_prompt, user_prompt)
        else:
            return self._call_openai(system_prompt, user_prompt)

    def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        """Call OpenAI SDK compatible API"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.temperature,
        )
        return response.choices[0].message.content

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        """Call Google Gemini using the native genai SDK"""
        model_name = self.model
        from google.genai import types
        
        response = self.genai_client.models.generate_content(
            model=model_name,
            contents=[
                types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)])
            ],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=self.temperature,
            )
        )
        return response.text
