# Requirements Document

## Introduction

This feature adds a separate Python program to the existing `YouTube_Python3_Upload_Video` repository that uploads videos in bulk from a single folder. The user supplies a folder path, and the program uploads each video file found in that folder to YouTube, one file at a time. For each video, the title is automatically derived from the file name with the video extension removed (for example, `Summer Trip.mp4` produces the title `Summer Trip`).

The new program reuses the existing repository's authentication pattern (the `client_secrets.json` OAuth flow, the `youtube.upload` scope, and the `get_authenticated_service` approach) and the existing resumable upload strategy with exponential-backoff retry, as established in `upload_video.py`. The program is delivered as a new standalone script and does not modify the existing single-video upload scripts.

## Glossary

- **Batch_Uploader**: The new Python program that uploads all video files from a user-specified folder to YouTube, processing one file at a time.
- **Authenticator**: The component of the Batch_Uploader that establishes an authenticated YouTube Data API service using OAuth 2.0 credentials from `client_secrets.json`, reusing the existing `get_authenticated_service` pattern.
- **Uploader**: The component of the Batch_Uploader that uploads a single video file using a resumable upload with exponential-backoff retry, reusing the existing `resumable_upload` strategy.
- **Folder_Path**: The filesystem directory path, supplied by the user, that the Batch_Uploader scans for video files.
- **Video_File**: A file in the Folder_Path whose extension matches the set of recognized video file extensions.
- **Recognized_Video_Extension**: A file extension in the configured set of video extensions that the Batch_Uploader treats as a Video_File (for example `.mp4`, `.mov`, `.avi`, `.mkv`, `.flv`, `.wmv`, `.webm`, `.m4v`).
- **Derived_Title**: The video title computed from a Video_File name by removing the file extension and the leading directory path.
- **Video_Metadata**: The set of attributes applied to an uploaded video, consisting of title, description, category, keywords, and privacy status.
- **YouTube_Data_API**: The YouTube Data API v3 used to insert videos via the `videos.insert` method.
- **MAX_RETRIES**: The configured maximum number of retry attempts for a single resumable upload, consistent with the existing scripts (10).
- **RETRIABLE_STATUS_CODES**: The set of HTTP status codes (500, 502, 503, 504) that trigger a retry of a resumable upload.

## Requirements

### Requirement 1: Accept a folder path from the user

**User Story:** As a content creator, I want to provide a folder path on the command line, so that the program knows which folder contains the videos to upload.

#### Acceptance Criteria

1. THE Batch_Uploader SHALL accept a single Folder_Path value through a command-line argument named `--folder`.
2. IF the `--folder` argument is not provided, THEN THE Batch_Uploader SHALL terminate without attempting any upload and report an error message indicating that a folder path is required.
3. IF the `--folder` argument is provided as an empty or whitespace-only value, THEN THE Batch_Uploader SHALL terminate without attempting any upload and report an error message indicating that a folder path is required.
4. IF the supplied Folder_Path does not exist, THEN THE Batch_Uploader SHALL terminate without attempting any upload and report an error message indicating that the folder path does not exist.
5. IF the supplied Folder_Path exists but is not a directory, THEN THE Batch_Uploader SHALL terminate without attempting any upload and report an error message indicating that the path is not a directory.

### Requirement 2: Discover video files in the folder

**User Story:** As a content creator, I want the program to find the video files in my folder, so that I do not have to list each file manually.

#### Acceptance Criteria

1. WHEN the Folder_Path exists and is a directory, THE Batch_Uploader SHALL identify each regular file located directly within the Folder_Path, and not within any subdirectory, whose final period-delimited extension matches a Recognized_Video_Extension as a Video_File.
2. WHEN comparing a file's final period-delimited extension to the Recognized_Video_Extension set, THE Batch_Uploader SHALL perform the comparison without case sensitivity.
3. WHEN scanning the Folder_Path, THE Batch_Uploader SHALL exclude every subdirectory entry, regardless of its name, from the set of Video_File entries.
4. WHEN scanning the Folder_Path, THE Batch_Uploader SHALL exclude every file that has no extension or whose final period-delimited extension is not a Recognized_Video_Extension from the set of Video_File entries.
5. WHEN more than one Video_File is identified, THE Batch_Uploader SHALL order the Video_File entries by file name in ascending lexicographic order.
6. IF the Folder_Path contains no Video_File entries, THEN THE Batch_Uploader SHALL report that no video files were found and terminate without attempting an upload and without recording an upload failure.

### Requirement 3: Derive the video title from the file name

**User Story:** As a content creator, I want each video's title to come from its file name without the extension, so that I do not have to enter a title for every video.

#### Acceptance Criteria

1. WHEN preparing to upload a Video_File, THE Batch_Uploader SHALL compute the Derived_Title from the Video_File name by removing the leading directory path and removing the final extension together with its separating period.
2. WHEN computing the Derived_Title, THE Batch_Uploader SHALL remove only the final extension and its separating period, and SHALL retain all other periods that appear within the file name.
3. WHEN computing the Derived_Title, THE Batch_Uploader SHALL apply the computed Derived_Title as the title field of the Video_Metadata for that Video_File.
4. IF removing the final extension from the Video_File name produces an empty Derived_Title, THEN THE Batch_Uploader SHALL set the Derived_Title to the full Video_File name with the leading directory path removed and the extension retained.
5. IF the Derived_Title exceeds 100 characters, THEN THE Batch_Uploader SHALL truncate the Derived_Title to its first 100 characters before applying it as the title field of the Video_Metadata.

### Requirement 4: Authenticate with the YouTube Data API

**User Story:** As a content creator, I want the program to authenticate with my YouTube account using the existing credentials, so that I can reuse my current setup.

#### Acceptance Criteria

1. THE Authenticator SHALL obtain credentials using the OAuth 2.0 client information in `client_secrets.json`.
2. THE Authenticator SHALL request the `https://www.googleapis.com/auth/youtube.upload` access scope.
3. WHEN previously stored credentials are absent, expired, or fail validation, THE Authenticator SHALL initiate the OAuth 2.0 authorization flow to obtain new credentials.
4. WHEN valid credentials are available, THE Authenticator SHALL build a YouTube Data API v3 service client authorized with those credentials.
5. WHEN the OAuth 2.0 authorization flow completes successfully, THE Authenticator SHALL persist the obtained credentials so that a subsequent run reuses them without repeating the authorization flow.
6. IF the `client_secrets.json` file is missing when authentication begins, THEN THE Authenticator SHALL terminate without building a service client and report a configuration message that identifies the expected location of `client_secrets.json`.
7. IF the OAuth 2.0 authorization flow does not complete successfully, THEN THE Authenticator SHALL terminate without building a service client and report an error message indicating that authentication failed.

### Requirement 5: Upload each video file sequentially

**User Story:** As a content creator, I want the program to upload my videos one at a time, so that each upload completes before the next begins.

#### Acceptance Criteria

1. WHEN at least one Video_File is identified, THE Uploader SHALL upload the identified Video_File entries with at most one upload in progress at any time, beginning the next Video_File upload only after the current Video_File upload has reached a terminal outcome of either a successful completion or a recorded failure.
2. WHEN uploading a Video_File, THE Uploader SHALL call the YouTube_Data_API `videos.insert` method with the Video_Metadata for that Video_File.
3. WHEN uploading a Video_File, THE Uploader SHALL transfer the file content using a resumable upload.
4. WHEN a Video_File upload completes successfully, THE Uploader SHALL report in the program output the video identifier assigned by the YouTube_Data_API for that Video_File.
5. WHEN all identified Video_File entries have been processed, THE Batch_Uploader SHALL report the total count of Video_File entries uploaded successfully and the total count of Video_File entries that failed, where the two counts together equal the number of identified Video_File entries.

### Requirement 6: Apply shared metadata to uploaded videos

**User Story:** As a content creator, I want to set a description, category, keywords, and privacy status for the batch, so that the uploaded videos share consistent metadata.

#### Acceptance Criteria

1. THE Batch_Uploader SHALL accept a command-line argument named `--description` and apply the supplied value as the description field of the Video_Metadata for every Video_File.
2. THE Batch_Uploader SHALL accept a command-line argument named `--category` and apply the supplied value as the category field of the Video_Metadata for every Video_File.
3. WHEN the `--keywords` argument is provided, THE Batch_Uploader SHALL split its value on comma characters, remove leading and trailing whitespace from each resulting value, discard empty values, and apply the remaining values as the keyword tags of the Video_Metadata for every Video_File.
4. THE Batch_Uploader SHALL accept a command-line argument named `--privacyStatus` restricted to the values `public`, `private`, and `unlisted`.
5. IF the `--privacyStatus` value is not one of `public`, `private`, or `unlisted`, THEN THE Batch_Uploader SHALL terminate and report the accepted privacy status values.
6. IF the `--description` argument is omitted, THEN THE Batch_Uploader SHALL apply the default description value `Test Description` as the description field of the Video_Metadata for every Video_File.
7. IF the `--category` argument is omitted, THEN THE Batch_Uploader SHALL apply the default category value `22` as the category field of the Video_Metadata for every Video_File.
8. IF the `--keywords` argument is omitted, THEN THE Batch_Uploader SHALL apply an empty keyword tag set as the keywords of the Video_Metadata for every Video_File.
9. IF the `--privacyStatus` argument is omitted, THEN THE Batch_Uploader SHALL apply the default privacy status value `public` as the privacy status field of the Video_Metadata for every Video_File.

### Requirement 7: Retry transient upload failures

**User Story:** As a content creator, I want the program to retry uploads that fail due to temporary errors, so that an unreliable connection does not abort an individual upload prematurely.

#### Acceptance Criteria

1. IF a resumable upload raises an HTTP error whose status code is in RETRIABLE_STATUS_CODES, THEN THE Uploader SHALL retry the upload of that Video_File.
2. IF a resumable upload raises a retriable transport-level error (a connection-level or I/O-level error consistent with the retriable exceptions used by the existing scripts), THEN THE Uploader SHALL retry the upload of that Video_File.
3. WHEN preparing the Nth retry attempt for a Video_File, where N is the count of retries already performed for that Video_File, THE Uploader SHALL wait for a randomized duration of no less than 0 seconds and no greater than 2 raised to the power of N seconds before that attempt begins.
4. IF the number of retry attempts for a Video_File exceeds MAX_RETRIES (10), THEN THE Uploader SHALL stop retrying that Video_File and record the upload of that Video_File as failed.
5. IF a resumable upload raises an HTTP error whose status code is not in RETRIABLE_STATUS_CODES, THEN THE Uploader SHALL record the upload of that Video_File as failed.

### Requirement 8: Continue the batch after an individual failure

**User Story:** As a content creator, I want the program to keep going when one video fails, so that one bad file does not stop the rest of my videos from uploading.

#### Acceptance Criteria

1. IF the upload of a Video_File is recorded as failed, THEN THE Batch_Uploader SHALL report the name of that Video_File.
2. IF the upload of a Video_File is recorded as failed AND at least one identified Video_File has not yet been processed, THEN THE Batch_Uploader SHALL continue with the next unprocessed Video_File without terminating the batch.
3. WHEN the batch concludes with at least one failed upload, THE Batch_Uploader SHALL report the name of each Video_File whose upload failed.
4. IF the upload of a Video_File is recorded as failed, THEN THE Batch_Uploader SHALL report an error indication describing the cause of the failure for that Video_File.
5. IF the upload of a Video_File is recorded as failed, THEN THE Batch_Uploader SHALL retain the recorded results of all previously successful Video_File uploads.

### Requirement 9: Provide a standalone program

**User Story:** As a developer, I want the batch upload capability delivered as a separate script, so that the existing single-video upload scripts remain unchanged.

#### Acceptance Criteria

1. THE Batch_Uploader SHALL be delivered as a single new Python script file whose filename is not equal to `upload_video.py` and not equal to `upload_with_captions.py`.
2. THE Batch_Uploader SHALL leave the file contents of `upload_video.py` and `upload_with_captions.py` byte-for-byte identical to their contents before the Batch_Uploader was added.
3. WHEN the Batch_Uploader is executed, THE Batch_Uploader SHALL complete its run without writing to, renaming, or deleting `upload_video.py` or `upload_with_captions.py`.
