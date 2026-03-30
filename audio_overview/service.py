"""
AudioOverviewService: orchestrates the full NotebookLM audio pipeline.

Pipeline stages and their approximate progress percentages:
  10% — Validating input
  20% — Creating notebook
  40% — Uploading sources
  60% — Requesting audio generation
  80% — Waiting for NotebookLM to render audio (the slow part)
 100% — Downloaded MP3 ready
"""

import asyncio
import re
from pathlib import Path
from typing import Optional

from notebooklm import NotebookLMClient

from .progress import ProgressReporter


class AudioOverviewService:
    """
    Generates a NotebookLM audio overview (podcast) from text content.

    Usage:
        service = AudioOverviewService(output_dir=Path("static/audio"))
        mp3_path = await service.generate(content=my_docs, title="My App Docs")
    """

    def __init__(
        self,
        output_dir: Path,
        progress: Optional[ProgressReporter] = None,
        client=None,  # Injected in tests; real usage creates from storage
        instructions: str = "Make it engaging and accessible to people with mid-level understanding of technical concepts",
    ):
        self._output_dir = Path(output_dir)
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._progress = progress or ProgressReporter()
        self._client = client  # None means "create a real client at runtime"
        self._instructions = instructions

    async def generate(self, content: str, title: str) -> Path:
        """
        Run the full pipeline: upload content -> generate audio -> download MP3.

        Args:
            content: The text to be turned into an audio overview.
            title:   Human-readable title used for the notebook and output filename.

        Returns:
            Path to the downloaded MP3 file.

        Raises:
            ValueError: If content is empty.
            RuntimeError: If any stage of the NotebookLM pipeline fails.
        """
        # --- Validate input before touching the API ---
        if not content or not content.strip():
            raise ValueError("content must not be empty")

        output_path = self._output_dir / f"{self._slugify(title)}.mp3"
        notebook_id: Optional[str] = None

        # Use injected client (tests) or create a real one
        client_context = (
            self._client
            if self._client is not None
            else await NotebookLMClient.from_storage(timeout=120.0)
        )

        async with client_context as client:
            try:
                # Stage 1: Create a fresh notebook for this generation request
                self._progress.report("Creating notebook...", 20)
                notebook = await client.notebooks.create(title)
                notebook_id = notebook.id

                # Stage 2: Upload the content as a text source
                self._progress.report("Uploading content as source...", 40)
                await client.sources.add_text(
                    notebook_id,
                    title,
                    content,
                    wait=True,  # Wait for indexing before generating
                )

                # Stage 3: Kick off audio generation (async job on NotebookLM's side)
                # Retry up to 3 times — CREATE_ARTIFACT can fail transiently,
                # and even a "successful" return may yield a phantom task_id.
                # We verify the task exists before committing to the long poll.
                self._progress.report("Requesting audio overview generation...", 60)
                task = None
                for attempt in range(3):
                    try:
                        task = await client.artifacts.generate_audio(
                            notebook_id,
                            instructions=self._instructions,
                        )
                        # The library returns a failed GenerationStatus (instead
                        # of raising) when rate-limited or quota-exceeded.
                        if task.is_failed:
                            raise RuntimeError(
                                f"Audio generation rejected: {task.error or 'unknown error'}"
                            )
                        # Brief pause then verify the task actually registered
                        await asyncio.sleep(3)
                        status = await client.artifacts.poll_status(
                            notebook_id, task.task_id
                        )
                        if status.is_failed:
                            raise RuntimeError(
                                f"Audio generation failed immediately: {status.error or 'unknown error'}"
                            )
                        break  # Task is real — proceed to wait
                    except Exception:
                        if attempt == 2:
                            raise
                        await asyncio.sleep(5)
                        self._progress.report(
                            f"Retrying audio generation (attempt {attempt + 2}/3)...", 60
                        )

                # Stage 4: Poll until NotebookLM finishes rendering.
                # Run a progress ticker alongside so the user sees elapsed time.
                self._progress.report(
                    "NotebookLM is rendering your podcast (0m 00s elapsed)...", 80
                )
                wait_task = asyncio.create_task(
                    client.artifacts.wait_for_completion(
                        notebook_id, task.task_id, timeout=900.0
                    )
                )
                start_time = asyncio.get_event_loop().time()
                while not wait_task.done():
                    await asyncio.sleep(5)
                    elapsed = int(asyncio.get_event_loop().time() - start_time)
                    mins, secs = divmod(elapsed, 60)
                    self._progress.report(
                        f"NotebookLM is rendering your podcast ({mins}m {secs:02d}s elapsed)...",
                        80,
                    )
                result = wait_task.result()
                if result.is_failed:
                    raise RuntimeError(
                        f"Audio generation failed: {result.error or 'unknown error'}"
                    )

                # Stage 5: Download the finished MP3
                self._progress.report("Downloading MP3...", 90)
                await client.artifacts.download_audio(notebook_id, str(output_path))

                self._progress.report("Audio overview ready!", 100)
                return output_path

            except Exception as exc:
                # Always clean up the temporary notebook, even on failure
                if notebook_id:
                    try:
                        await client.notebooks.delete(notebook_id)
                    except Exception:
                        pass  # Don't mask the original exception
                raise

    @staticmethod
    def _slugify(text: str) -> str:
        """Convert a title to a URL/filename-safe slug. e.g. 'My Doc' -> 'my-doc'"""
        slug = text.lower().strip()
        slug = re.sub(r"[^\w\s-]", "", slug)
        slug = re.sub(r"[\s_]+", "-", slug)
        slug = re.sub(r"-+", "-", slug)
        return slug[:80]  # Cap length to keep filenames sane
