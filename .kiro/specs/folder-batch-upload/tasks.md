# Implementation Plan: Folder Batch Upload

- [x] 1. Script skeleton + constants + UploadError (Req 4.2, 9.1-9.3)
- [x] 2. Pure logic: derive_title, is_recognized_video, parse_keywords (Req 2.2,2.4,3.x,6.3,6.8)
- [x] 3. Filesystem: validate_folder, discover_video_files (Req 1.x,2.x)
- [x] 4. Authenticator: get_authenticated_service (Req 4.x)
- [x] 5. Uploader: build_body, initialize_upload, resumable_upload (Req 5.2,5.3,7.x)
- [x] 6. Batch orchestrator: upload_folder, print_summary, BatchResult (Req 5.x,8.x)
- [x] 7. main() + argparse wiring (Req 1.1,2.6,6.x)
- [ ]* 8. Property/example/integration/smoke tests with hypothesis (Properties 1-9)

Note: upload_video.py and upload_with_captions.py remain unchanged.
