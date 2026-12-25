"""ClipDrop for Windows. No startup entry or background service."""
import language
from language import tr
import ctypes
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
import qrcode
from link import Server, addresses
from sync import Sync

BG, INK, GRAY, WHITE = "#f4f5fb", "#202240", "#646982", "#ffffff"
VIOLET, PALE, GREEN = "#5744d9", "#eeecff", "#007a63"
FONT = "Microsoft YaHei UI"


class Clipboard:
    def __init__(self, root):
        self.root = root
        self.api = ctypes.windll.user32
        self.excluded = [self.api.RegisterClipboardFormatW(s) for s in (
            "ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore",
            "CanIncludeInClipboardHistory", "CanUploadToCloudClipboard")]

    def sequence(self):
        return self.api.GetClipboardSequenceNumber()

    def read(self):
        if (not self.api.IsClipboardFormatAvailable(13) or
                any(self.api.IsClipboardFormatAvailable(i) for i in self.excluded)):
            return ""
        return self.root.clipboard_get()

    def write(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()


def qr(url, limit):
    code = qrcode.QRCode(border=4, error_correction=qrcode.constants.ERROR_CORRECT_M)
    code.add_data(url)
    code.make(fit=True)
    matrix = code.get_matrix()
    im = tk.PhotoImage(width=len(matrix), height=len(matrix))
    im.put(" ".join("{"+" ".join("#1f2040" if bit else "white" for bit in row)+"}"
                    for row in matrix))
    return im.zoom(max(1,limit//len(matrix)), max(1,limit//len(matrix)))


def frame(parent, color=WHITE, **kw):
    return tk.Frame(parent, bg=color, bd=0, **kw)


def label(parent, text, size=10, color=INK, bold=False, **kw):
    return tk.Label(parent, text=text, font=(FONT, size, "bold" if bold else "normal"),
                    fg=color, bg=parent["bg"], bd=0, padx=0, pady=0, **kw)


def button(parent, title, command, main=False):
    return tk.Button(parent, text=title, command=command, cursor="hand2", relief="flat", bd=0,
                     padx=11, pady=8, fg=WHITE if main else VIOLET,
                     bg=VIOLET if main else PALE, activebackground="#4736b8",
                     activeforeground=WHITE, disabledforeground="#9396b1",
                     font=(FONT,10,"bold"))


def clock(value):
    return f"{value//60:02d}:{value%60:02d}"


class App:
    def __init__(self, root, clip=None):
        self.root = root
        self.clip = clip or Clipboard(root)
        self.server = self.sync = self.photo = None
        self.stage = None
        self.content = {}
        root.title(tr("ClipDrop  ·  Shared clipboard", "ClipDrop  ·  共享剪贴板"))
        root.configure(bg=BG)
        icon = Path(__file__).with_name("app.ico")
        if icon.exists():
            root.iconbitmap(str(icon))
        self.scale = max(1, root.winfo_fpixels("1i")/96)
        px=lambda n: round(n*self.scale)
        root.minsize(px(750),px(502))
        root.geometry(f"{px(788)}x{px(550)}")
        root.protocol("WM_DELETE_WINDOW",self.close)
        top=frame(root,BG)
        top.pack(fill="x",padx=21,pady=(17,14))
        size=px(38)
        logo=tk.Canvas(top,width=size,height=size,bd=0,highlightthickness=0,bg=VIOLET)
        logo.pack(side="left",padx=(0,10))
        for m,c in [(14,WHITE),(9,"#82f0d4")]:
            logo.create_rectangle(px(m),px(m-1),px(m+14),px(m+16),outline=c,width=px(2),fill=VIOLET)
        label(top,"ClipDrop",17,INK,True).pack(side="left")
        label(top,tr("Shared clipboard   /   0.2", "共享剪贴板   /   0.2"),10,GRAY).pack(side="left",padx=14,pady=(5,0))
        self.locale=button(top, tr("中文", "English"), self.switch_language)
        self.locale.configure(padx=7, pady=4)
        self.locale.pack(side="right", padx=(12, 0))
        self.badge=label(top,tr("●  Offline", "●  未配对"),10,GRAY,True)
        self.badge.pack(side="right")
        self.history_window=None
        self.history_rev=-1
        self.history_button=button(top,tr("History  0", "共享历史  0"),self.open_history)
        self.history_button.pack(side="right",padx=16)
        self.info=label(root,tr("Trusted networks only  ·  Unencrypted HTTP  ·  Never share passwords or verification codes", "仅在可信私人网络使用  ·  HTTP 明文传输  ·  不要复制密码或验证码"),9,GRAY)
        self.info.pack(side="bottom",anchor="w",padx=22,pady=12)
        body=frame(root,BG)
        body.pack(fill="both",expand=True,padx=20)
        left=frame(body,width=px(273))
        left.pack(side="left",fill="y",padx=(0,14))
        left.pack_propagate(False)
        label(left,tr("Pair your phone", "配对手机"),12,INK,True).pack(anchor="w",padx=16,pady=(15,8))
        row=frame(left)
        row.pack(fill="x",padx=16)
        self.reload=button(row,tr("Refresh", "刷新"),self.refresh_ip)
        self.reload.configure(pady=4,padx=7)
        self.reload.pack(side="right",padx=(6,0))
        self.ip=ttk.Combobox(row,state="readonly",width=14,font=(FONT,10))
        self.ip.pack(side="left",fill="both",expand=True)
        self.main=button(left,tr("Show QR code", "生成配对码"),self.toggle,True)
        self.main.pack(side="bottom",fill="x",padx=16,pady=(10,15))
        self.desc=label(left,"",9,GRAY,justify="center",wraplength=px(245))
        self.desc.pack(side="bottom",padx=6)
        self.mid=frame(left)
        self.mid.pack(fill="both",expand=True)
        right=frame(body,BG)
        right.pack(fill="both",expand=True)
        syncbar=frame(right,BG)
        syncbar.pack(side="bottom",fill="x",pady=(13,0))
        self.inbox=button(syncbar,tr("Receive only", "只接收手机输入"),self.toggle_receive)
        self.inbox.pack(side="left",fill="x",expand=True,padx=(0,7))
        self.auto=button(syncbar,tr("Two-way sync  ·  10 min", "开启双向同步  ·  10 分钟"),self.toggle_live,True)
        self.auto.pack(side="left",fill="x",expand=True)
        self.auto.configure(state="disabled",bg="#e4e5f2")
        for key,title,btn,fn in (("pc",tr("PC → Phone", "电脑 → 手机"),tr("Send clipboard", "发送当前剪贴板"),self.send),
                                 ("phone",tr("Phone → PC", "手机 → 电脑"),tr("Copy to PC", "复制到电脑"),self.copy)):
            card=frame(right)
            card.pack(fill="both",expand=True,pady=(0 if key=="pc" else 13,0))
            bar=frame(card)
            bar.pack(fill="x",padx=15,pady=(12,8))
            label(bar,title,11,INK,True).pack(side="left")
            action=button(bar,btn,fn)
            action.configure(pady=5,state="disabled")
            action.pack(side="right")
            area=tk.Text(card,height=2,width=16,bd=0,relief="flat",font=(FONT,11),
                         padx=11,pady=9,wrap="char",bg="#f7f8fc",selectbackground=VIOLET,
                         highlightthickness=0,state="disabled")
            area.pack(padx=15,pady=(0,14),fill="both",expand=True)
            self.content[key]=[area,action,None]
        self.refresh_ip()
        self.render(None)
        self.tick()

    def switch_language(self):
        if self.server:
            return
        language.chinese = not language.chinese
        self.root.after_cancel(self.timer)
        for child in self.root.winfo_children():
            child.destroy()
        self.__init__(self.root, self.clip)

    def note(self,msg):
        self.info.configure(text=msg)

    def open_history(self):
        if not self.server or not self.server.room.state()["approved"]:
            return
        if self.history_window:
            self.history_window.lift()
            return
        window=self.history_window=tk.Toplevel(self.root,bg=BG)
        window.title(tr("ClipDrop · Session history", "ClipDrop · 本次配对历史"))
        window.geometry(f"{round(590*self.scale)}x{round(510*self.scale)}")
        window.minsize(round(495*self.scale),round(415*self.scale))
        window.protocol("WM_DELETE_WINDOW",self.close_history)
        top=frame(window,BG)
        top.pack(fill="x",padx=16,pady=(15,8))
        label(top,tr("History", "共享历史"),13,INK,True).pack(side="left")
        label(top,tr("30 items · Cleared on disconnect", "最多 30 条 · 断开即清空"),9,GRAY).pack(side="left",padx=10)
        button(top,tr("Clear both", "清空两端"),lambda:self.edit_history("/clear")).pack(side="right")
        self.query=tk.StringVar()
        search=frame(window)
        search.pack(fill="x",padx=16,pady=(0,8))
        label(search,tr("Search", "搜索"),10,GRAY).pack(side="left",padx=10)
        tk.Entry(search,textvariable=self.query,relief="flat",font=(FONT,11)).pack(fill="x",padx=4,pady=7)
        bar=frame(window,BG)
        bar.pack(side="bottom",fill="x",padx=16,pady=13)
        self.hist_actions=[]
        for caption,action in [(tr("Copy to PC", "复制到电脑"),"copy"),(tr("Toggle star", "收藏 / 取消"),"/star"),(tr("Delete", "删除"),"/delete")]:
            b=button(bar,caption,lambda op=action:self.edit_history(op),action=="copy")
            b.pack(side="left",padx=(0,8))
            self.hist_actions.append(b)
        self.preview=tk.Text(window,height=4,wrap="char",font=(FONT,10),relief="flat",padx=10,pady=8,state="disabled")
        self.preview.pack(side="bottom",fill="x",padx=16,pady=(8,0))
        pane=frame(window)
        pane.pack(fill="both",expand=True,padx=16)
        scroll=ttk.Scrollbar(pane)
        scroll.pack(side="right",fill="y")
        self.rows=tk.Listbox(pane,font=(FONT,11),relief="flat",highlightthickness=0,
                             selectbackground=VIOLET,activestyle="none",exportselection=False,
                             yscrollcommand=scroll.set)
        scroll.configure(command=self.rows.yview)
        self.rows.pack(side="left",fill="both",expand=True,padx=5,pady=6)
        self.rows.bind("<<ListboxSelect>>",lambda _:self.preview_row())
        self.rows.bind("<Double-Button-1>",lambda _:self.edit_history("copy"))
        self.query.trace_add("write",lambda *_:self.refresh_history())
        self.current=[]
        self.refresh_history()

    def close_history(self):
        if self.history_window:
            self.history_window.destroy()
            self.history_window=None
            self.current=[]
            self.query=None

    def selected(self):
        indices=self.rows.curselection()
        return self.current[indices[0]] if indices and indices[0]<len(self.current) else None

    def preview_row(self):
        item=self.selected()
        for b in self.hist_actions:
            b.configure(state="normal" if item else "disabled")
        self.preview.configure(state="normal")
        self.preview.delete("1.0","end")
        self.preview.insert("1.0",item["text"] if item else tr("No matching items", "暂无匹配记录"))
        self.preview.configure(state="disabled")

    def refresh_history(self):
        if not self.server or not self.history_window:
            return
        old=self.selected()
        s=self.server.room.state()
        self.history_rev=s["revision"]
        q=self.query.get().casefold()
        self.current=sorted((x for x in s["history"] if q in x["text"].casefold()), key=lambda x:not x["star"])
        self.rows.delete(0,"end")
        selection=0
        for i,item in enumerate(self.current):
            if old and old["id"]==item["id"]:
                selection=i
            tag={"voice":tr("Voice", "语音"),"scan":tr("Scan", "扫码")}.get(item["kind"],tr("PC", "电脑") if item["source"]=="pc" else tr("Phone", "手机"))
            snippet=" ".join(item["text"].split())[:90]
            self.rows.insert("end",f'{"★" if item["star"] else "  "}  {item["time"]}   {tag}    {snippet}')
        if self.current:
            self.rows.selection_set(selection)
            self.rows.see(selection)
        self.preview_row()

    def edit_history(self,op):
        item=self.selected()
        if not self.server or (not item and op!="/clear"):
            return
        if op=="copy":
            self.sync.receive(item["text"])
            return
        if op=="/clear" and not messagebox.askyesno(tr("Clear history", "清空记录"),tr("Clear all items and stars on both devices? System clipboards will keep their contents.", "清除两端本次全部记录，包括收藏？系统剪贴板不受影响。"),parent=self.history_window):
            return
        if not self.server:
            return
        try:
            self.server.room.edit(op,item["id"] if item else None,not item["star"] if item else False)
        except (ValueError,PermissionError) as e:
            self.note(str(e) or tr("History changed. Select the item again.", "记录已变更，请重新选择"))
        self.refresh_history()

    def refresh_ip(self):
        old=self.ip.get()
        items=addresses()
        self.ip["values"]=items
        self.ip.set(old if old in items else items[0] if items else "")

    def toggle(self):
        if self.server:
            self.stop()
            return
        if not self.ip.get():
            self.refresh_ip()
        if not self.ip.get():
            self.note(tr("No local address found. Connect to private Wi-Fi or a hotspot and refresh.", "未找到局域网地址。请连接私人 Wi-Fi 或手机热点后刷新。"))
            return
        try:
            self.start(self.ip.get())
        except (ValueError,OSError) as err:
            self.note(tr("Could not start. Refresh and retry · ", "无法启动，请刷新网卡后重试 · ")+str(err))

    def start(self,host):
        self.server=Server(host)
        self.sync=Sync(self.server.room,self.clip,self.note)
        self.ip.configure(state="disabled")
        self.locale.configure(state="disabled")
        self.reload.configure(state="disabled")
        self.main.configure(text=tr("Stop pairing", "停止配对"),bg=PALE,fg=VIOLET)
        self.note(tr("Scan with your phone camera and open in a browser  ·  Unencrypted HTTP on trusted networks only", "用手机相机扫码，在系统浏览器打开  ·  HTTP 明文，仅限可信网络"))
        self.render(self.server.room.state())

    def approve(self):
        if not self.server.room.approve():
            self.note(tr("Phone offline. Keep the page open on your phone.", "手机未在线，请保持手机页面打开"))
            return
        self.note(tr("Paired  ·  Manual sharing is on. Choose a sync mode to automate it.", "已配对  ·  当前为手动模式，自动同步须单独开启"))
        self.render(self.server.room.state())

    def send(self):
        if self.sync:
            self.sync.send()

    def copy(self):
        if self.server:
            text=self.server.room.state()["phone"]
            if text:
                self.sync.receive(text)

    def toggle_receive(self):
        if not self.server:
            return
        active=self.server.room.state()["receive"]
        if not active and not messagebox.askokcancel(tr("Receive from your phone for 10 minutes?", "只接收手机输入 10 分钟？"),
                tr("Text, scans and transcripts sent from your phone will replace your PC clipboard. This mode never reads your PC clipboard automatically and stays active while you switch to the camera.\n\nUse a trusted network and check the text before pasting.", "手机发送的文字、扫码和语音转写结果会覆盖电脑剪贴板。此模式不会自动读取电脑剪贴板，手机切换相机时仍会保留接收权限。\n\n只在可信网络使用，粘贴前请检查内容。"),
                parent=self.root,default="cancel"):
            return
        if self.sync and self.sync.enable(not active,receive_only=True):
            self.render(self.server.room.state())
            self.note(tr("Receive only is off", "已关闭单向接收") if active else tr("Receive only  ·  Send from your phone, then press Ctrl + V on your PC", "只接收手机输入  ·  手机发送后，在电脑按 Ctrl + V 粘贴"))
        else:
            self.note(tr("Phone offline. Return to the paired page.", "手机不在线，请回到配对页面"))

    def toggle_live(self):
        if not self.server:
            return
        active=self.server.room.state()["live"]
        if not active and not messagebox.askokcancel(tr("Enable two-way sync for 10 minutes?", "开启 10 分钟双向同步？"),
                tr("New text you copy will go to your phone over unencrypted HTTP. Text from the phone will replace your PC clipboard.\n\n", "接下来复制的新文字会以 HTTP 明文发给已配对的手机，手机发来的文字会覆盖电脑剪贴板。\n\n") +
                tr("Use a trusted private network. Avoid passwords, verification codes and private text. Sync pauses when the phone page goes into the background.", "只在可信私人网络使用，避免复制密码、验证码和其他隐私。手机页面离开前台会暂停同步。"),
                parent=self.root,default="cancel"):
            return
        if self.sync and self.sync.enable(not active):
            self.note(tr("Sync paused", "已暂停自动同步") if active else tr("Sharing new copies  ·  Pause before copying sensitive text", "正在同步新复制的文字  ·  复制敏感内容前请先暂停"))
        else:
            self.note(tr("Phone offline. Return to the paired page.", "手机不在线，请回到配对页面"))

    def draw(self,stage,s):
        for item in self.mid.winfo_children():
            item.destroy()
        self.photo=None
        group=frame(self.mid)
        group.place(relx=.5,rely=.5,anchor="center")
        if stage=="qr":
            url = self.server.url.replace("/#", "/#zh.") if language.chinese else self.server.url
            self.photo=qr(url,round(218*self.scale))
            tk.Label(group,image=self.photo,bg=WHITE,bd=0).pack()
        elif stage=="verify":
            label(group,tr("Check the code on your phone", "核对手机上的数字"),10,GRAY).pack()
            label(group,s["code"][:3]+" "+s["code"][3:],25,VIOLET,True).pack(pady=12)
            button(group,tr("Allow connection", "允许连接"),self.approve,True).pack(fill="x")
        else:
            c=tk.Canvas(group,width=180,height=110,bg=WHITE,bd=0,highlightthickness=0)
            c.pack()
            c.create_oval(34,0,144,110,fill="#f0efff",outline="")
            c.create_rectangle(18,29,101,81,fill=WHITE,outline=INK,width=3)
            c.create_line(10,86,109,86,fill=INK,width=4)
            c.create_rectangle(119,19,161,90,fill=WHITE,outline=VIOLET,width=3)
            c.create_line(134,83,147,83,fill=VIOLET,width=3)
            c.create_line(72,46,140,46,arrow="last",fill=VIOLET,width=3)
            c.create_line(140,61,72,61,arrow="last",fill=GREEN,width=3)
            label(group,{"idle":tr("Pair over Wi-Fi", "同一网络，扫码连接"),"manual":tr("Phone connected", "手机已连接"),"live":tr("Two-way sync", "双向同步中"),
                         "away":tr("Waiting for phone", "等待手机返回")}[stage],12,INK,True).pack(pady=(8,0))

    def render(self,s):
        self.history_button.configure(text=tr("History", "共享历史") + f"  {len(s['history']) if s else 0}",
                                      state="normal" if s and s["approved"] else "disabled")
        if self.history_window and s and s["revision"]!=self.history_rev:
            self.refresh_history()
        if not s:
            stage,badge,desc="idle",tr("Offline", "未配对"),tr("Use the same private Wi-Fi network\nor your phone's hotspot", "电脑和手机连同一私人网络\n也可以使用手机的个人热点")
        elif not s["approved"]:
            stage="verify" if s["code"] else "qr"
            badge=tr("Check code", "等待确认") if s["code"] else tr("Scan to pair", "等待扫码")
            desc=(tr("Approve only if the codes match", "仅在两端数字一致时允许连接") if s["code"] else tr("Scan with your camera", "请用手机相机扫码"))+"  "+clock(s["left"])
        elif not s["online"]:
            stage,badge,desc="away",tr("Paused", "已暂停"),tr("Return to your phone to resume", "请回到手机页面，重新开启同步")
        else:
            stage="live" if s["live"] else "manual"
            badge=tr("Syncing", "同步中") if s["live"] else tr("Manual", "手动分享")
            desc=tr("Session ends in  ", "本次连接剩余  ")+clock(s["left"])+tr("\nKeep the phone page in view", "\n保持手机网页在前台")
        if stage!=self.stage:
            if self.stage=="live" and stage in ("manual","away") and not (s and s["receive"]):
                self.note(tr("Sync paused  ·  You can restart it when your phone is back", "自动同步已暂停  ·  确认手机在线后可以重新开启"))
            self.stage=stage
            self.draw(stage,s)
            if s and s["approved"]:
                self.main.configure(text=tr("Disconnect and clear", "断开并清空"))
        rx=s["receive"] if s else 0
        self.inbox.configure(state="normal" if rx or stage in ("manual","live") else "disabled",
                             text=tr("Stop receiving  ·  ", "停止接收  ·  ")+clock(rx) if rx else tr("Receive only", "只接收手机输入"),
                             bg=GREEN if rx else PALE,fg=WHITE if rx else VIOLET)
        self.badge.configure(text=tr("●  Receive only", "●  只接收") if rx else "●  "+badge,fg=GREEN if rx or stage in ("live","manual") else GRAY)
        self.desc.configure(text=tr("Receiving from phone only\nSession ends in ", "仅接收手机发送的内容\n配对剩余 ")+clock(s["left"]) if rx else desc)
        self.auto.configure(text=tr("Pause sync  ·  ", "暂停同步  ·  ")+clock(s["live"]) if stage=="live" else tr("Two-way sync  ·  10 min", "开启双向同步  ·  10 分钟"),
                            state="normal" if stage in ("manual","live") else "disabled",
                            bg=GREEN if stage=="live" else VIOLET if stage=="manual" else "#e4e5f2")
        for key,items in self.content.items():
            area,act,previous=items
            value=s[key] if s else ""
            act.configure(state="normal" if (stage in ("manual","live") if key=="pc" else bool(value)) else "disabled")
            if value==previous:
                continue
            items[2]=value
            placeholder=tr("Send manually or enable sync and copy text.", "手动发送，或开启同步后复制新文字") if key=="pc" else tr("Text from your phone will appear here.", "手机发来的文字会显示在这里")
            area.configure(state="normal",fg=INK if value else GRAY)
            area.delete("1.0","end")
            area.insert("1.0",value or placeholder)
            area.configure(state="disabled")

    def tick(self):
        if self.server:
            self.sync.tick()
            state=self.server.room.state()
            if state["closed"]:
                self.stop()
            else:
                self.render(state)
        self.timer = self.root.after(350,self.tick)

    def stop(self):
        self.close_history()
        if self.server:
            self.server.close()
        self.server=self.sync=None
        self.ip.configure(state="readonly")
        self.locale.configure(state="normal")
        self.reload.configure(state="normal")
        self.main.configure(text=tr("Show QR code", "生成配对码"),bg=VIOLET,fg=WHITE)
        self.render(None)
        self.note(tr("Disconnected  ·  History cleared. Your system clipboard is unchanged.", "连接已关闭，临时消息已清空  ·  已复制到系统剪贴板的内容保留"))

    def close(self):
        if self.server:
            self.server.close()
        self.root.destroy()


if __name__=="__main__":
    ctypes.windll.user32.SetProcessDPIAware()
    root=tk.Tk()
    App(root)
    root.mainloop()
