# ClipDrop

**English** · [简体中文](README.zh-CN.md)

Scan barcodes on your phone and paste a whole column into Excel on Windows. You can also move text, links and voice notes between devices without opening a chat or installing a phone app.

**[Download ClipDrop.exe for Windows x64](https://github.com/Formxlity/ClipDrop/releases/latest/download/ClipDrop.exe)** · [Release notes and SHA-256](https://github.com/Formxlity/ClipDrop/releases/latest)

Portable, unsigned preview. No account, browser extension or Python installation required. Choose **中文** on the PC before pairing for Chinese on both devices.

## Try it with a spreadsheet

1. Connect both devices to the same trusted private Wi-Fi network or personal hotspot. Open `ClipDrop.exe`, choose the PC's local IPv4 address and click **Show QR code**.
2. Scan with your phone camera and open the page in your browser. Click **Allow connection** on the PC only if the six digits match.
3. Choose **Receive only** on the PC. On your phone, open **Scan** and take a photo or select up to 30 images, one barcode per image. QR, EAN and Code 128 are supported. Photos are decoded on the phone.
4. Review the rows and tap **Send column to PC**. In Excel, format the destination column as **Text** to keep leading zeros. Select the first cell and press **Ctrl + V**. ClipDrop never simulates keystrokes.

## Choose what gets shared

| Mode | PC to phone | Phone to PC |
| --- | --- | --- |
| Manual, the default | Click **Send clipboard** | Click **Copy to PC** after receiving text |
| Receive only, 10 minutes | No automatic clipboard reads | Each send replaces your PC clipboard, even after switching to the camera |
| Two-way sync, 10 minutes | Newly copied text is shared automatically | Each send replaces your PC clipboard |

On your phone, tap **Copy to phone** or press and hold the text if the browser blocks copying. Two-way sync pauses when the page goes into the background or stops responding. Return to the page and re-enable sync on the PC.

- **Voice**. Dictate with your phone keyboard or send a short recording to Windows for local transcription. Review the result before sending text. Keyboard dictation may use your provider's cloud service. PC transcription requires a US English or Mandarin Windows desktop speech recognizer. Use a WAV file if browser recording fails. The limit is 20 seconds and 8 MB.
- **History**. Search up to 30 shared items, star up to 10 and delete from either device. The oldest unstarred items are discarded first. Each batch of scans counts as one item. Text is limited to 16 KB per send.
- **Pairing**. A QR code works once for five minutes. One browser can connect for up to 30 minutes. After a page refresh, disconnect on the PC and pair again.

## Privacy and limits

**Traffic, including audio, uses unencrypted HTTP. Use only a trusted private network.** Keep the QR code private. Pairing confirms the browser but does not encrypt traffic. Avoid passwords, login codes and sensitive data. Pause sync before copying private text in any app. Check received text before pasting into spreadsheets or terminals.

ClipDrop starts listening only when you request a pairing code. Session history and stars stay in memory. Disconnecting clears them, but system clipboards and copies you saved elsewhere remain. ClipDrop does not save audio files. It has no cloud relay, startup service or background phone sync.

If the phone cannot connect, check the chosen IPv4 address, Wi-Fi client isolation and Windows firewall permissions on your private network. Keep your firewall enabled.

## Build on Windows

Tested with Python 3.14 x64, .NET Framework 4.8 and PyInstaller 6.22.3. Node.js is used for the barcode tests.

```powershell
python -m pip install -r requirements.txt
python -m pip install pyinstaller==6.22.3
.\build.ps1
node tests/barcodes.cjs
python app.py
```

The build compiles the speech helper, runs the Python tests and bundles `dist/ClipDrop.exe`. Tests use loopback networking and a simulated clipboard. The browser includes [ZXing JS 0.21.3](https://github.com/zxing-js/library). See [third-party licenses](licenses).
