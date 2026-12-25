"""
demo.py - End-to-end LexSecure demonstration.

Run from the repo root:
    python -m examples.demo            # receiver types the key (hidden input)
    python -m examples.demo --auto     # receiver step uses the key automatically

The key is printed ONLY because this is a demo. In the real system it travels
on a separate secure channel and is never shown next to the image.
"""

import sys
from pathlib import Path

from integration.pipeline import (
    create_key,
    describe_send_error,
    open_secure_message,
    send_secure_message,
)

MESSAGE = "Confidential: the settlement offer is 250,000 USD and expires Friday."
OUTPUT = Path("output/stego_demo.png")


def main(auto: bool):
    print("=== SENDER ===")
    key_text, fingerprint = create_key()
    print("Secret key (share separately!):", key_text)
    print("Key fingerprint               :", fingerprint)
    print("Message                       :", MESSAGE)

    try:
        png = send_secure_message(MESSAGE, key_text)
    except Exception as error:
        print("Sending failed:", describe_send_error(error))
        return

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(png)
    print(f"Stego image saved             : {OUTPUT} ({len(png)} bytes)")

    print("\n=== RECEIVER ===")
    image = OUTPUT.read_bytes()

    wrong_key, _ = create_key()
    result = open_secure_message(image, wrong_key)
    print("Attempt with a WRONG key      :", result.error_message)

    if auto:
        entered = key_text
    else:
        import getpass
        entered = getpass.getpass("Enter the secret key (hidden): ")

    result = open_secure_message(image, entered)
    if result.ok:
        print("Attempt with the CORRECT key  : OK")
        print("Recovered message             :", result.message)
        print("Matches original              :", result.message == MESSAGE)
    else:
        print("Could not open the message    :", result.error_message)


if __name__ == "__main__":
    main(auto="--auto" in sys.argv)