"""Apply the Windows app color preference to Tk windows as it changes."""

import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk
import winreg

from .windows import user


PERSONALIZE = r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
DARK_TITLE_BAR = 20
THEME_POLL_MS = 1_000

dwm = ctypes.WinDLL('dwmapi')
dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
dwm.DwmSetWindowAttribute.restype = ctypes.c_long


def prefers_dark_apps():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, PERSONALIZE) as key:
            return winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] == 0
    except OSError:
        return False


class SystemTheme:
    def __init__(self, root):
        self.root = root
        self.style = ttk.Style(root)
        self.light_theme = self.style.theme_use()
        self.style.theme_create('silentanator-dark', parent='clam')
        self.dark = None
        self.timer = None
        root.bind('<Map>', self.window_mapped, add='+')
        root.bind_class('Toplevel', '<Map>', self.window_mapped, add='+')
        root.bind('<Destroy>', self.cancel_poll, add='+')
        self.poll()

    def cancel_poll(self, event):
        if event.widget is self.root and self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None

    def window_mapped(self, event):
        if isinstance(event.widget, (tk.Tk, tk.Toplevel)):
            self.title_bar(event.widget)

    def title_bar(self, window):
        if not window.overrideredirect():
            handle = user.GetParent(window.winfo_id()) or window.winfo_id()
            value = wintypes.BOOL(self.dark)
            dwm.DwmSetWindowAttribute(handle, DARK_TITLE_BAR, ctypes.byref(value), ctypes.sizeof(value))

    def poll(self):
        self.refresh()
        self.timer = self.root.after(THEME_POLL_MS, self.poll)

    def refresh(self):
        dark = prefers_dark_apps()
        if dark == self.dark:
            return
        self.dark = dark
        self.style.theme_use('silentanator-dark' if dark else self.light_theme)
        self.style.configure('TLabel', font=('Segoe UI', 10))
        self.style.configure('TButton', padding=7)

        if dark:
            background, field, foreground, control = '#202124', '#17181b', '#f1f2f4', '#303238'
            border, hover, disabled = '#51545d', '#3c3f47', '#a4a8b0'
            selection = '#355d8a'
            self.style.configure('.', background=background, fieldbackground=field, foreground=foreground,
                                 bordercolor=border, darkcolor=control, lightcolor=control, troughcolor=field,
                                 selectbackground=selection, selectforeground=foreground, arrowcolor=foreground,
                                 insertcolor=foreground)
            self.style.configure('TButton', background=control)
            self.style.configure('TNotebook.Tab', background=control)
            self.style.configure('TScrollbar', background=control)
            self.style.configure('TProgressbar', background='#70a9e9')
            self.style.map('.', foreground=[('disabled', disabled)])
            self.style.map('TButton', background=[('pressed', border), ('active', hover)])
            self.style.map('TNotebook.Tab', background=[('selected', background), ('active', hover)])
            self.style.map('TCombobox', fieldbackground=[('readonly', field), ('disabled', background)])
            self.style.map('TCheckbutton', indicatorcolor=[('selected', '#70a9e9'), ('!selected', control)])
            status = '#a9c9ef'
        else:
            background, field, foreground = 'SystemButtonFace', 'SystemWindow', 'SystemWindowText'
            selection, status = 'SystemHighlight', '#395575'

        self.style.configure('Status.TLabel', foreground=status)
        self.style.configure('Notice.TLabel', background=field, foreground=foreground, padding=(14, 9))
        selection_text = foreground if dark else 'SystemHighlightText'
        text_colors = {'background': field, 'foreground': foreground, 'insertbackground': foreground,
                       'selectbackground': selection, 'selectforeground': selection_text}
        for option, color in text_colors.items():
            self.root.option_add(f'*Text.{option}', color)
            if option != 'insertbackground':
                self.root.option_add(f'*TCombobox*Listbox.{option}', color)

        widgets = [self.root]
        while widgets:
            widget = widgets.pop()
            widgets.extend(widget.winfo_children())
            if isinstance(widget, (tk.Tk, tk.Toplevel)) and not widget.overrideredirect():
                widget.configure(background=background)
                self.title_bar(widget)
            elif isinstance(widget, tk.Text):
                widget.configure(**text_colors)
            elif isinstance(widget, tk.Canvas) and not widget.winfo_toplevel().overrideredirect():
                widget.configure(background=background)
