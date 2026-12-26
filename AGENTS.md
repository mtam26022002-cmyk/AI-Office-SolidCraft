# Worker contract

Read the assigned ticket and this file. Use only its `design_dir`; one worker per task folder. Preserve `original_user_request`, use millimetres unless explicitly stated, name each body and feature, and ensure boolean targets resolve to the intended named body. Through holes must cross the full wall thickness (`through-all` when supported by the installed command schema). Do not claim an export that does not exist.

Write the SolidCraft source `.sc`, source script JSON, required exports, and render PNGs under `design_dir`. Before submitting, run SolidCraft eval and check body count, bbox, volume, and each hole location/diameter. If a `to`/target resolution warning occurs, use the exact body name from eval/timeline and rerun.

Submit a UTF-8 JSON manifest at `tasks/submissions/<worker>/<task_id>.json` with fields `sc_file`, `script_file`, `exports` (absolute paths), and `summary`. A file-queue worker should save deliverables to the assigned folder and submit the manifest using `submit-task.ps1`. Never write into another worker's folder or overwrite another task's `.sc`.

Ticket correction feedback is in `previous_feedback`; increment/obey attempt and stop after attempt 3. Do not edit config/global C-drive settings. Do not print credentials or include unnecessary project files in model prompts.
