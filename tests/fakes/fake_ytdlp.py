"""Stand-in for yt-dlp.exe used by tests; never touches the network."""

import json
import sys
import time
from pathlib import Path


def main(argv: list[str]) -> int:
    url = argv[-1]
    if "-J" in argv:
        if "unsupported" in url:
            print(f"ERROR: Unsupported URL: {url}", file=sys.stderr)
            return 1
        print(json.dumps({"title": "Fake title", "extractor_key": "Fake", "thumbnail": None}))
        return 0
    if "fail" in url:
        print("ERROR: Unable to extract video data", file=sys.stderr)
        return 1
    template = argv[argv.index("-o") + 1]
    delay = 30.0 if "slow" in url else 0.05
    for step in range(1, 6):
        print(f"FP|{step * 100}|500|NA|1000.0|{5 - step}", flush=True)
        time.sleep(delay)
    print("FPPP", file=sys.stderr, flush=True)
    target = Path(template.replace("%(ext)s", "mp4"))
    target.write_text("video")
    line = f"FPFILE|{target}\n".encode()
    # Split a multi-byte character across two writes, as a real pipe may deliver it.
    cut = line.index("ó".encode()) + 1 if "ó" in str(target) else len(line)
    sys.stdout.buffer.write(line[:cut])
    sys.stdout.buffer.flush()
    time.sleep(0.2)
    sys.stdout.buffer.write(line[cut:])
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
