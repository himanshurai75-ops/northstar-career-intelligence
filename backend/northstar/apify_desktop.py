"""Standalone Windows client for the existing private alert inbox."""
from backend.northstar.local_runtime import configure
from datetime import datetime
from queue import Empty, Queue
from threading import Thread
import re
import time
import tkinter as tk
from tkinter import ttk, messagebox


def profiles(search):
    result={}
    for p in search.ALERTS.iterdir():
        if p.is_dir() and not p.is_symlink() and re.fullmatch('[0-9a-f]{32}',p.name):
            code=p.name[-8:]
            if code in result:
                raise ValueError('Ambiguous profile')
            result[code]=search.BASE/p.name
    return result


class Connector:
    def __init__(self,root,search):
        self.root=root
        self.search=search
        self.results=Queue()
        self.busy=False
        self.folders=profiles(search)
        if not self.folders:
            raise ValueError('No alert profile')
        root.title('Northstar  |  Apify discovery')
        main=tk.Frame(root,bg='#f6f8f7',padx=28,pady=20)
        main.pack(fill='both',expand=True)
        def label(text,size=10,bold=False,color='#17354a'):
            item=tk.Label(main,text=text,bg='#f6f8f7',fg=color,anchor='w',
                justify='left',wraplength=490,font=('Segoe UI',size,'bold' if bold else 'normal'))
            item.pack(fill='x',pady=4)
            return item
        label('NORTHSTAR   /   JOB ALERTS',10,True,'#08786e')
        label('Connect your Apify account',18,True)
        label('Match the profile code shown under Job alerts in Northstar.')
        self.profile=ttk.Combobox(main,state='readonly',values=list(self.folders))
        self.profile.pack(fill='x',pady=4)
        if len(self.folders)==1:
            self.profile.current(0)
        self.profile.bind('<<ComboboxSelected>>',self.change)
        label('Existing Apify API token',10,True)
        self.key=ttk.Entry(main,show='*',font=('Segoe UI',12),exportselection=False)
        self.key.pack(fill='x',ipady=5)
        label('Free plan only. Northstar stops scheduling at $4 per billing cycle. Windows encrypts your key. Only generic job queries go to Apify.')
        bar=tk.Frame(main,bg='#f6f8f7')
        bar.pack(fill='x',pady=8)
        self.connect=tk.Button(bar,text='Connect and start scans',command=self.submit,
            bg='#076e68',fg='white',relief='flat',padx=15,pady=8,font=('Segoe UI',10,'bold'))
        self.connect.pack(side='left')
        self.off=ttk.Button(bar,text='Disconnect',command=self.disconnect)
        self.off.pack(side='right')
        self.status=label('',10,True,'#076e68')
        self.balance=label('')
        label('Daily LinkedIn jobs and posts, Mon/Thu iimjobs, Wed Naukri, Fri noon Indeed. Keep this window open or minimised for scheduled scans. Open Job alerts and click Refresh alerts to view imported links.')
        self.change()
        self.key.focus_set()
        self.root.after(250,self.poll)

    def change(self,event=None):
        self.key.delete(0,'end')
        self.folder=self.folders.get(self.profile.get())
        self.running=False
        self.next_check=0
        if self.folder:
            self.show(self.search.summary(self.folder))
        else:
            self.status.config(text='Choose your profile code.')
            self.off.config(state='disabled')
        self.connect.config(state='normal' if self.folder else 'disabled')

    def show(self,state):
        self.off.config(state='normal' if state['connected'] else 'disabled')
        self.connect.config(text='Replace token' if state['connected'] else 'Connect and start scans')
        self.running=state['connected']
        if not self.running:
            self.status.config(text='Ready for your existing token.')
            self.balance.config(text='')
            return
        self.status.config(text=state['message'] or 'Connected')
        self.next_check=state.get('next') or 0
        when=datetime.fromtimestamp(self.next_check).strftime('%d %b, %I:%M %p') if self.next_check else 'now'
        if state.get('used') is not None:
            self.balance.config(text='Account usage $%.3f  |  Cutoff $%.2f  |  Next check %s'%(state['used'],state['ceiling'],when))

    def submit(self):
        token=self.key.get().strip()
        if not token:
            self.status.config(text='Enter the token first.')
            return
        self.key.delete(0,'end')
        self.run('connect',token)

    def disconnect(self):
        if messagebox.askyesno('Disconnect Apify','Remove the encrypted token and stop future scans for this profile?'):
            self.run('disconnect')

    def run(self,action,token=None):
        if self.busy or not self.folder:
            return
        self.busy=True
        for item in [self.profile,self.key,self.connect,self.off]:
            item.config(state='disabled')
        self.status.config(text={'connect':'Checking your free allowance...', 'scan':'Searching for jobs...', 'disconnect':'Disconnecting...'}[action])
        def task():
            try:
                if action=='scan':
                    self.search.tick(self.folder)
                    state=self.search.summary(self.folder)
                else:
                    validated=self.search.validate_token(token) if token else None
                    state=self.search.update_token(self.folder,validated)
                self.results.put((state,None))
            except self.search.HTTPException as error:
                self.results.put((None,error.detail))
            except Exception:
                self.results.put((None,'Could not complete the check. Check your network and local folder access.'))
        Thread(target=task,daemon=True).start()

    def poll(self):
        try:
            state,error=self.results.get_nowait()
        except Empty:
            pass
        else:
            self.busy=False
            self.profile.config(state='readonly')
            self.key.config(state='normal')
            self.connect.config(state='normal')
            self.show(state or self.search.summary(self.folder))
            if error:
                self.next_check=max(self.next_check,time.time()+3600)
                self.status.config(text=error)
        if self.running and not self.busy and time.time()>=self.next_check:
            self.run('scan')
        self.root.after(500,self.poll)


if __name__=='__main__':
    configure()
    window=tk.Tk()
    try:
        from backend.northstar import apify_search
        Connector(window,apify_search)
    except Exception:
        window.withdraw()
        messagebox.showerror('Apify connector','Unable to load the Northstar alert profile. Check the installation and your Windows account.')
        window.destroy()
    else:
        window.mainloop()

