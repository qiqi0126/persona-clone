# -*- coding: utf-8 -*-
r"""改「示例角色」的人设 —— 桌面编辑器（保存即生效）

- 直接编辑 profile/style_card.md / friend_profile.md
- 保存前自动备份到 profile\backups\
- 保存后校验读回内容，并等待 shadow_runner 写入 applied.json 确认重载
- 也可用 --selftest 做无界面自检
"""
import hashlib
import io
import json
import os
import shutil
import socket
import sys
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = os.path.join(ROOT, 'profile')
APP = os.path.join(ROOT, 'app')
BACKUP = os.path.join(PROFILE, 'backups')
APPLIED = os.path.join(PROFILE, 'applied.json')
RELOAD_PORT = 47891

CARDS = [
    ('① 说话风格卡（style_card）', os.path.join(PROFILE, 'style_card.md'), 'style_sha256'),
    ('② 对象 / 关系画像（friend_profile）', os.path.join(PROFILE, 'friend_profile.md'), 'friend_sha256'),
]


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(path):
    if not os.path.exists(path):
        return ''
    with open(path, 'rb') as f:
        return sha_bytes(f.read())


def read_text(path):
    with io.open(path, 'r', encoding='utf-8') as f:
        return f.read()


def daemon_running():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        return s.connect_ex(('127.0.0.1', RELOAD_PORT)) == 0
    except Exception:
        return False
    finally:
        s.close()


def read_applied():
    try:
        with io.open(APPLIED, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}


def selftest():
    print('--- persona_editor selftest ---')
    for title, path, key in CARDS:
        if not os.path.exists(path):
            print('MISSING', path)
            continue
        t = read_text(path)
        print('OK', os.path.basename(path), 'chars=', len(t), 'sha=', sha_file(path)[:16])
    print('daemon_running=', daemon_running())
    print('applied=', json.dumps(read_applied(), ensure_ascii=False)[:300])
    try:
        import tkinter
        print('tkinter=', tkinter.TkVersion)
    except Exception as e:
        print('tkinter ERR', repr(e))
    return 0


def run_gui():
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext

    class Editor(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title('改「示例角色」的人设 — 保存即生效')
            self.geometry('1020x760')
            self.minsize(800, 520)
            self.font = ('Microsoft YaHei UI', 11)
            os.makedirs(BACKUP, exist_ok=True)

            top = tk.Frame(self)
            top.pack(fill='x', padx=10, pady=(10, 4))
            tk.Label(top, text='改「示例角色」的人设', font=('Microsoft YaHei UI', 16, 'bold')).pack(anchor='w')
            tk.Label(top,
                     text='直接修改文字，点「保存当前页并生效」。保存后自动备份并让守护进程重新加载；不需要重启任何东西。',
                     font=('Microsoft YaHei UI', 10), fg='#555').pack(anchor='w', pady=(4, 6))

            bar = tk.Frame(self)
            bar.pack(fill='x', padx=10, pady=4)
            tk.Button(bar, text='💾 保存当前页并生效  (Ctrl+S)', command=self.save_current,
                      font=self.font, bg='#2b6cb0', fg='white', padx=10).pack(side='left')
            tk.Button(bar, text='↻ 重新从磁盘载入', command=self.reload_current,
                      font=self.font).pack(side='left', padx=6)
            tk.Button(bar, text='🕘 恢复此页上一个备份', command=self.restore_last_backup,
                      font=self.font).pack(side='left', padx=6)
            tk.Button(bar, text='📁 打开目录', command=lambda: os.startfile(PROFILE),
                      font=self.font).pack(side='right')

            self.nb = ttk.Notebook(self)
            self.nb.pack(fill='both', expand=True, padx=10, pady=6)
            self.texts = []
            for title, path, key in CARDS:
                fr = tk.Frame(self.nb)
                self.nb.add(fr, text=title)
                st = scrolledtext.ScrolledText(fr, wrap='word', undo=True, font=self.font)
                st.pack(fill='both', expand=True)
                try:
                    st.insert('1.0', read_text(path))
                except Exception as e:
                    st.insert('1.0', '（读取失败：%r）' % (e,))
                self.texts.append(st)

            self.status = tk.StringVar(value='正在读取状态...')
            tk.Label(self, textvariable=self.status, anchor='w', justify='left',
                     font=('Microsoft YaHei UI', 9), fg='#555').pack(fill='x', padx=10, pady=(0, 8))

            self.bind('<Control-s>', lambda e: self.save_current())
            self.bind('<F5>', lambda e: self.reload_current())
            self.after(500, self.refresh_status)
            self.protocol('WM_DELETE_WINDOW', self.on_close)

        def refresh_status(self):
            try:
                ap = read_applied()
                run = daemon_running()
                state = '运行中 ✓' if run else '未运行 ✗'
                latest = ap.get('at', '—')
                if ap:
                    latest += '  style=' + str(ap.get('style_sha256', ''))[:10] + ' friend=' + str(ap.get('friend_sha256', ''))[:10]
                msg = '自动回复守护：' + state + '   最近加载：' + latest
                if not run:
                    msg += '   （守护没跑：修改会保存，等它启动后自动生效）'
                self.status.set(msg)
            except Exception as e:
                self.status.set('状态读取失败：%r' % (e,))
            self.after(2000, self.refresh_status)

        def cur_index(self):
            return self.nb.index('current')

        def save_current(self):
            idx = self.cur_index()
            title, path, key = CARDS[idx]
            st = self.texts[idx]
            text = st.get('1.0', 'end-1c')
            if len(text.strip()) < 20:
                messagebox.showerror('没保存', '当前内容太短（<20 字），不可能是一份有效人设。没有保存。')
                return
            if not text.endswith('\n'):
                text += '\n'
            try:
                old = read_text(path) if os.path.exists(path) else ''
                os.makedirs(BACKUP, exist_ok=True)
                if old:
                    bak = os.path.join(BACKUP, '%s_%s.md' % (os.path.splitext(os.path.basename(path))[0],
                                                           datetime.now().strftime('%Y%m%d_%H%M%S_%f')))
                    with io.open(bak, 'w', encoding='utf-8') as f:
                        f.write(old)
                tmp = path + '.tmp'
                with io.open(tmp, 'w', encoding='utf-8', newline='\n') as f:
                    f.write(text)
                os.replace(tmp, path)
                check = read_text(path)
                if check != text:
                    raise RuntimeError('写入后读回不一致')
                newsha = sha_bytes(text.encode('utf-8'))
            except Exception as e:
                messagebox.showerror('保存失败', repr(e))
                return

            # 主动检查内存里能否加载（等同守护每轮做的 load_context）
            load_msg = ''
            try:
                if APP not in sys.path:
                    sys.path.insert(0, APP)
                import reply_engine
                msgs, style, friend, mem = reply_engine.load_all()
                load_msg = '；内存加载校验通过（style %d 字 / friend %d 字 / 记忆 %d 条）' % (
                    len(style), len(friend), len(mem))
            except Exception as e:
                load_msg = '；⚠ 加载校验失败：' + repr(e)[:120]

            # 等守护写 applied.json 确认（最多 7 秒）
            ok = False
            ap = {}
            for _ in range(35):
                ap = read_applied()
                if ap.get(key) == newsha:
                    ok = True
                    break
                time.sleep(0.2)
                self.update()

            st.edit_reset()
            if ok:
                messagebox.showinfo('已保存并生效', '✅ 已保存并生效。\n守护进程已确认加载新版（%s…）。\n下一条回复会用新版人设。%s' % (newsha[:12], load_msg))
            elif daemon_running():
                messagebox.showinfo('已保存（守护稍后加载）',
                                    '已保存并校验通过。\n守护进程约每 5 秒检查一次，会很快加载；最迟下一条新消息前生效。' + load_msg)
            else:
                messagebox.showinfo('已保存（守护未运行）',
                                    '已保存并校验通过。\n但自动回复守护现在没在运行；它启动时会自动加载新版。' + load_msg)
            self.refresh_status()

        def reload_current(self):
            idx = self.cur_index()
            title, path, key = CARDS[idx]
            st = self.texts[idx]
            st.delete('1.0', 'end')
            st.insert('1.0', read_text(path))
            st.edit_reset()
            messagebox.showinfo('已重新载入', '已从磁盘重新载入：\n' + path)

        def restore_last_backup(self):
            idx = self.cur_index()
            title, path, key = CARDS[idx]
            stem = os.path.splitext(os.path.basename(path))[0]
            cand = []
            try:
                for fn in os.listdir(BACKUP):
                    if fn.startswith(stem + '_') and fn.endswith('.md'):
                        cand.append(os.path.join(BACKUP, fn))
            except Exception:
                pass
            if not cand:
                messagebox.showinfo('没有备份', '还没有备份。')
                return
            cand.sort(key=lambda p: os.path.getmtime(p), reverse=True)
            src = cand[0]
            if not messagebox.askyesno('恢复备份', '把当前文字换回这个备份的内容（还没有保存）？\n' + src):
                return
            self.texts[idx].delete('1.0', 'end')
            self.texts[idx].insert('1.0', read_text(src))
            messagebox.showinfo('已放入编辑框', '已载入备份；点「保存当前页并生效」才会真正生效。')

        def on_close(self):
            if messagebox.askokcancel('退出', '确定关闭人设编辑器？（没保存的修改会丢）'):
                self.destroy()

    Editor().mainloop()


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        sys.exit(selftest())
    run_gui()
