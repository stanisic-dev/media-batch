# Security policy

media-batch runs locally on files you choose. It opens untrusted images and videos, so decoder bugs matter.

## What I treat as a security issue

- A crafted image or video that makes media-batch write outside the chosen output folder
- A file name or rename pattern that escapes the output folder or overwrites an existing file
- Running a program other than the configured ffmpeg

Decoder crashes inside Pillow or ffmpeg themselves are upstream issues; I will still pin or work around them.

## Reporting

Email **stanisic.dev@gmail.com** with steps and, if possible, the file. Please do not open a public issue.
You will get an answer within a few days.

## Supported versions

The latest release. Fixes are released as patch versions.
