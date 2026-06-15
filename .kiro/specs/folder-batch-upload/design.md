# Design Document

## Overview

The `folder-batch-upload` feature adds a new standalone Python script (`upload_folder.py`) to the
`YouTube_Python3_Upload_Video` repository. It scans a single user-supplied folder for video files and
uploads each one to YouTube, one at a time, deriving each video's title from its file name (extension removed).

It reuses the conventions from `upload_video.py`: oauth2client auth (`flow_from_clientsecrets` + `Storage`
+ `run_flow`, scope `youtube.upload`, `build("youtube","v3",...)`), resumable upload
(`MediaFileUpload(chunksize=-1, resumable=True)` + `next_chunk()` loop, `MAX_RETRIES=10`,
`RETRIABLE_STATUS_CODES=(500,502,503,504)`, exponential backoff `random.random()*(2**retry)`), and argparse.

Differences from the single-video script: input is a folder (not --file); title is derived per file;
the script performs a batch of sequential uploads with continue-on-failure and a final summary.
Existing scripts are left unchanged.

## Architecture

CLI/argparse -> folder validation -> video discovery -> authenticate -> batch loop
(derive title -> build body -> resumable upload -> record success/failure) -> final summary.

Pure logic (no I/O): derive_title, parse_keywords, is_recognized_video.
Filesystem: validate_folder, discover_video_files.
Auth: get_authenticated_service. Upload: build_body, initialize_upload, resumable_upload.
Orchestration: upload_folder, print_summary, main.

## Correctness Properties

1. Discovery returns exactly the sorted set of qualifying regular files (subdirs + unrecognized/extensionless excluded), ascending lexicographic order. (Req 2.1,2.3,2.4,2.5)
2. Extension recognition is case-insensitive. (Req 2.2)
3. Title derivation: strips path + only final extension, retains other periods, non-empty fallback, length <=100. (Req 3.1,3.2,3.4,3.5)
4. Metadata construction applies derived title + shared fields to every file. (Req 3.3,6.1,6.2)
5. Keyword parsing yields trimmed, non-empty tags; empty input -> empty list. (Req 6.3,6.8)
6. Privacy validation accepts exactly public/private/unlisted. (Req 6.5)
7. Batch accounting + continue-on-failure: counts sum to total, failed names exact, prior successes retained, never stops early. (Req 5.5,8.2,8.3,8.5)
8. Backoff stays within bounds 0..2**N. (Req 7.3)
9. Whitespace-only folder paths are rejected. (Req 1.3)

(Full design with diagrams, data models, error-handling tables, and testing strategy is tracked in the spec.)
