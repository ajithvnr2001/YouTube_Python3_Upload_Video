#!/usr/bin/python
"""Batch-upload every video in a folder to YouTube.

Each video's title is derived from its file name (extension removed).
Reuses the authentication and resumable-upload patterns from upload_video.py.
Existing scripts are not modified.
"""

import httplib2
import os
import random
import sys
import time

from apiclient.discovery import build
from apiclient.errors import HttpError
from apiclient.http import MediaFileUpload
from oauth2client.client import flow_from_clientsecrets
from oauth2client.file import Storage
from oauth2client.tools import argparser, run_flow

httplib2.RETRIES = 1

MAX_RETRIES = 10
RETRIABLE_EXCEPTIONS = (httplib2.HttpLib2Error, IOError)
RETRIABLE_STATUS_CODES = [500, 502, 503, 504]

CLIENT_SECRETS_FILE = "client_secrets.json"

YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_API_SERVICE_NAME = "youtube"
YOUTUBE_API_VERSION = "v3"

MISSING_CLIENT_SECRETS_MESSAGE = """
WARNING: Please configure OAuth 2.0

To make this sample run you will need to populate the client_secrets.json file
found at:

   %s

with information from the API Console
https://console.cloud.google.com/
""" % os.path.abspath(os.path.join(os.path.dirname(__file__), CLIENT_SECRETS_FILE))

VALID_PRIVACY_STATUSES = ("public", "private", "unlisted")

RECOGNIZED_VIDEO_EXTENSIONS = (
    ".mp4", ".mov", ".avi", ".mkv", ".flv", ".wmv", ".webm", ".m4v",
)
MAX_TITLE_LENGTH = 100

class UploadError(Exception):
    """Raised when a single file's upload terminally fails."""
    pass

class BatchResult(object):
    def __init__(self, succeeded, failed):
        self.succeeded = succeeded  # list of (filename, video_id)
        self.failed = failed        # list of (filename, reason)

# ----- Pure logic (no I/O) -----

def derive_title(filename):
    base = os.path.basename(filename)
    root, _ext = os.path.splitext(base)
    title = root if root != "" else base
    return title[:MAX_TITLE_LENGTH]

def is_recognized_video(filename):
    _root, ext = os.path.splitext(filename)
    return ext.lower() in RECOGNIZED_VIDEO_EXTENSIONS

def parse_keywords(raw):
    if not raw:
        return []
    return [k.strip() for k in raw.split(",") if k.strip() != ""]

# ----- Filesystem logic -----

def validate_folder(folder):
    if folder is None or folder.strip() == "":
        exit("Please specify a folder path using the --folder= parameter.")
    if not os.path.exists(folder):
        exit("The specified folder does not exist: %s" % folder)
    if not os.path.isdir(folder):
        exit("The specified path is not a directory: %s" % folder)

def discover_video_files(folder):
    names = []
    for entry in os.listdir(folder):
        full = os.path.join(folder, entry)
        if not os.path.isfile(full):
            continue
        if is_recognized_video(entry):
            names.append(entry)
    return sorted(names)

# ----- Authentication (reused pattern) -----

def get_authenticated_service(args):
    flow = flow_from_clientsecrets(CLIENT_SECRETS_FILE,
                                   scope=YOUTUBE_UPLOAD_SCOPE,
                                   message=MISSING_CLIENT_SECRETS_MESSAGE)
    storage = Storage("%s-oauth2.json" % sys.argv[0])
    credentials = storage.get()
    if credentials is None or credentials.invalid:
        credentials = run_flow(flow, storage, args)
    return build(YOUTUBE_API_SERVICE_NAME, YOUTUBE_API_VERSION,
                 http=credentials.authorize(httplib2.Http()))

# ----- Uploader -----

def build_body(title, options):
    tags = parse_keywords(options.keywords)
    return dict(
        snippet=dict(
            title=title,
            description=options.description,
            tags=tags if tags else None,
            categoryId=options.category,
        ),
        status=dict(privacyStatus=options.privacyStatus),
    )

def initialize_upload(youtube, file_path, title, options):
    body = build_body(title, options)
    insert_request = youtube.videos().insert(
        part=",".join(body.keys()),
        body=body,
        media_body=MediaFileUpload(file_path, chunksize=-1, resumable=True),
    )
    return resumable_upload(insert_request)

def resumable_upload(insert_request):
    response = None
    error = None
    retry = 0
    while response is None:
        try:
            print("Uploading file...")
            status, response = insert_request.next_chunk()
            if response is not None:
                if 'id' in response:
                    return response['id']
                raise UploadError(
                    "The upload failed with an unexpected response: %s" % response)
        except HttpError as e:
            if e.resp.status in RETRIABLE_STATUS_CODES:
                error = "A retriable HTTP error %d occurred:
%s" % (
                    e.resp.status, e.content)
            else:
                raise
        except RETRIABLE_EXCEPTIONS as e:
            error = "A retriable error occurred: %s" % e

        if error is not None:
            print(error)
            retry += 1
            if retry > MAX_RETRIES:
                raise UploadError("No longer attempting to retry.")
            max_sleep = 2 ** retry
            sleep_seconds = random.random() * max_sleep
            print("Sleeping %f seconds and then retrying..." % sleep_seconds)
            time.sleep(sleep_seconds)
            error = None

# ----- Batch orchestration -----

def print_summary(succeeded, failed, total):
    print("
===== Batch upload summary =====")
    print("Total video files: %d" % total)
    print("Succeeded: %d" % len(succeeded))
    print("Failed:    %d" % len(failed))
    if failed:
        print("Failed files:")
        for name, reason in failed:
            print("  - %s (%s)" % (name, reason))

def upload_folder(youtube, folder, files, options):
    succeeded = []
    failed = []
    for name in files:
        path = os.path.join(folder, name)
        title = derive_title(name)
        print("
Uploading '%s' as title '%s'..." % (name, title))
        try:
            video_id = initialize_upload(youtube, path, title, options)
            succeeded.append((name, video_id))
            print("Uploaded '%s' as video id %s" % (name, video_id))
        except Exception as e:
            failed.append((name, str(e)))
            print("Failed to upload '%s': %s" % (name, e))
    print_summary(succeeded, failed, total=len(files))
    return BatchResult(succeeded, failed)

def main():
    argparser.add_argument("--folder", help="Folder containing videos to upload")
    argparser.add_argument("--description", help="Video description",
                           default="Test Description")
    argparser.add_argument("--category", default="22",
                           help="Numeric video category.")
    argparser.add_argument("--keywords", help="Video keywords, comma separated",
                           default="")
    argparser.add_argument("--privacyStatus", choices=VALID_PRIVACY_STATUSES,
                           default=VALID_PRIVACY_STATUSES[0],
                           help="Video privacy status.")
    args = argparser.parse_args()

    validate_folder(args.folder)
    files = discover_video_files(args.folder)
    if not files:
        print("No video files found in: %s" % args.folder)
        return

    youtube = get_authenticated_service(args)
    try:
        upload_folder(youtube, args.folder, files, args)
    except HttpError as e:
        print("An HTTP error %d occurred:
%s" % (e.resp.status, e.content))

if __name__ == '__main__':
    main()
