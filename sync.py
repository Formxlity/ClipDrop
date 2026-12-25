"""Explicit, short-lived clipboard sync. The GUI calls tick on its main thread."""
from language import tr
from link import validate


class Sync:
    def __init__(self, room, clipboard, feedback):
        self.room, self.clip, self.note = room, clipboard, feedback
        self.seen = 0
        self.mark = None
        self.echo = None

    def enable(self, yes, receive_only=False):
        with self.room.lock:
            if not self.room.set_live(yes,receive_only):
                return False
            self.seen = self.room.state()["version"]
            # Never transmit text already present when enabling.
            self.mark = self.clip.sequence() if yes and not receive_only else None
            self.echo = None
            return True

    def receive(self, text):
        try:
            self.clip.write(text)
            self.echo = text.replace("\r\n","\n")
            self.mark = self.clip.sequence()
            self.note(tr("Copied to your PC  ·  Press Ctrl + V to paste", "已写入电脑剪贴板，按 Ctrl + V 粘贴"))
        except Exception:
            self.note(tr("Clipboard busy. Try Copy to PC again.", "剪贴板忙，稍后点「复制到电脑」重试"))

    def send(self, automatic=False):
        try:
            value = self.clip.read()
            if not value:
                if not automatic:
                    self.note(tr("No text to share. Protected items are skipped.", "没有可分享的文字，受保护的内容会跳过"))
                return
            if automatic and self.echo == value.replace("\r\n","\n"):
                self.echo = None
                return
            self.echo = None
            if self.room.from_pc(validate(value), automatic):
                self.note(tr("Sent  ·  Tap Copy to phone on your phone", "已发到手机  ·  手机端点「复制」即可使用"))
            else:
                self.note(tr("Open the paired page on your phone.", "请在手机上打开已配对的页面"))
        except ValueError as e:
            self.note(str(e))
        except Exception:
            self.note(tr("Clipboard unavailable. Copy the text again.", "剪贴板暂不可用，请重新复制"))

    def tick(self):
        state = self.room.state()
        if state["version"] != self.seen:
            self.seen = state["version"]
            if (state["live"] or state["receive"]) and state["phone"]:
                self.receive(state["phone"])
            elif state["phone"]:
                self.note(tr("New text from your phone  ·  Click Copy to PC", "手机发来新文字  ·  点「复制到电脑」即可使用"))
        if state["live"]:
            seq = self.clip.sequence()
            if seq != self.mark:
                self.mark = seq
                self.send(True)
        else:
            self.echo = self.mark = None
