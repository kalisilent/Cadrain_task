"""Original app-specific shells for synthetic work screens."""
from html import escape

def bar(left, right='', cls='bar'):
    return f'<div class="{cls}"><div>{left}</div><div>{right}</div></div>'

def shell(app, people, body, nav):
    def tag(k,n=0):
        return f'<span data-p="{k}">{escape(people[n][k])}</span>'
    def rail(title, tail=''):
        return f'<aside><strong>{title}</strong>{nav}{tail}</aside>'
    def main(content, side='', right=''):
        return f'<main>{side}<section>{content}</section>{right}</main>'
    def panel(title,items):
        return '<div class="panel"><h2>'+title+'</h2>'+''.join(f'<p><small>{k}</small><br>{v}</p>' for k,v in items)+'</div>'
    dots='<span class="dots">● <i>●</i> <b>●</b></span>'
    if app=='form':
        tabs=bar('◉ &nbsp; Contacts &nbsp; × &nbsp; │ &nbsp; New customer &nbsp; × &nbsp; │ &nbsp; ＋','—　 □　 ×','tabs')
        address=bar('←　 →　 ↻ &nbsp; │ &nbsp; ◇　portal.example.org/customers/new','☆　 ⋮')
        details=panel('Record settings',[('Assigned to','Customer success　⌄'),('Status','●　Pending review'),('Source','Manual entry'),('Notifications','Off')])
        return tabs+address+bar('<b>◈ &nbsp; Relay</b>　　 Directory　　 Activity　　 Reports','?　 Help　 ◉','brand')+main(
            '<div class="wrap"><small>Directory　/　Customers　/　Create</small><h1>New customer</h1><div class="split">'+body+details+'</div></div>')
    if app=='settings':
        return bar(dots+'　　 Preferences','Search settings　⌕','tabs')+main(
            '<h1>Profile</h1>'+bar('<b>◎　 Personal workspace</b><br><small>Manage your public profile and account details</small>','Edit photo')+
            body+bar('Show online status','<b>●　Enabled</b>'),rail('Studio settings','<small>OTHER</small>Billing<br>Integrations<br>About'))
    if app=='chat':
        side=rail('✦　Fieldwork　⌄','<small>CHANNELS</small>＃　weekly-sync<br>＃　helpdesk<br>＃　off-topic<small>DIRECT MESSAGES</small>●　'+tag('person',1)+'<br>○　'+tag('person',2))
        top=bar('←　 →　　 ⌕　 Search Fieldwork','Help　 ◉','brand')
        info=panel('Channel details',[('Purpose','Coordinate new accounts and share progress with support.'),('Members','●　'+tag('person')+'<br>●　'+tag('person',1)),('Pinned','Onboarding checklist'),('Files','Contact card.png')])
        return top+main(bar('<b>#　onboarding</b>　　 Messages　　 Files','☆　 ⋮')+'<center>Today</center>'+body.replace('Write a message…','Message #onboarding')+'<small>＋　 B　 I　 ≡　 ☺　 @　　 Attach a file</small>',side,info)
    if app=='email':
        messages=[(tag('person'),'Revised delivery details','10:23'),('Purchasing','Order review','09:42'),('Product updates','What changed this week','09:18'),('Support','Case closed','Yesterday'),('Events','Your calendar summary','Mon'),('Operations','Review the delivery plan','Mon')]
        inbox='<div class="inbox"><h2>Inbox　　 <small>Filter　⌄</small></h2>'+''.join(f'<article><small style="float:right">{tm}</small><b>{sender}</b><br>{title}<br><em>View conversation…</em></article>' for sender,title,tm in messages)+'</div>'
        top=bar('<b>✉　Post</b>　　　 ⌕　 Search all mail','Calendar　　 Tasks　　 ⚙','brand')
        return top+main(bar('↶　 Archive　　 Delete　　 Move to　⌄','1 of 26　 ‹　 ›')+body+'<div class="box">↶　 Reply all　　　 →　 Forward</div>',rail('＋　Compose','<small>FOLDERS</small>Receipts<br>Customers<br>Travel')+inbox)
    if app=='ticket':
        info=panel('Properties',[('Status','●　In progress'),('Priority','↑　High'),('Assignee',tag('person',1)),('Team','Account support'),('Labels','Access　 •　 Email'),('Due','Tomorrow')])
        return bar('<b>◆　 Issueboard</b>　　 Support　 /　 Active tickets','⌕　 Search　　　 ＋ Create')+main(
            '<small>SUPPORT　 /　 INVITATIONS</small><h1>Ticket details</h1>'+body+'<div class="box"><em>Write a reply…</em><footer>＋　 B　 I　 ☺ <button>Send reply</button></footer></div>',
            rail('Views','<small>SAVED FILTERS</small>Due today<br>Unassigned<br>High priority'),info)
    if app=='crm':
        return bar('<b>◈　Relay</b>　　　 Sales　　　 Marketing　　　 Service','⌕　 Search　　 ⚙　 ◉','brand')+main(
            bar('<h1>Customers</h1>','Import　　　 <button>＋ Add contact</button>','heading')+
            bar('<b>All contacts</b>　　 My accounts　　 Recently added','＋ Add view')+
            bar('⌕　 Search contacts　　　 Filter　⌄　　　 Sort　⌄','Edit columns　　 ⋮')+body+
            bar(f'Showing 1–{len(people)} of {len(people)}','‹　　 1　　 ›'),rail('Sales','<small>SHORTCUTS</small>Activity feed<br>Forecasts<br>Tasks'))
    if app=='sheet':
        toolbar=bar('<b>▦　 Customer directory</b>　　 File　 Edit　 View　 Insert　 Data　 Tools','✓ Saved　　 Share','brand')
        return toolbar+bar('↶　 ↷　 │　 100%　⌄　 │　 Arial　⌄　 11　　 <b>B</b>　 <i>I</i>　 U　　 ≡　　 Σ　⌄','Filter　⌄')+bar('A2　⌄　　 │　　 <i>fx</i>　　 '+tag('person'))+body+bar('＋　　 <b>Contacts　⌄</b>　　　 Approvals　　 Pending','100%　　 −　 ──●──　 ＋','status')
    if app=='document':
        top=bar('<b>▤　 Account handover</b>　　 ☆　　 <small>All changes saved</small>','Comments　　 <button>Share</button>')
        return top+bar('File　 Edit　 View　 Insert　 Format　 Tools　　 │　　 ↶　 ↷　　 100%　⌄　 │　 Normal text　⌄　　 B　 I　 U','Editing　⌄')+main('<div class="ruler"></div>'+body,rail('Outline','Delivery details<br>Next steps'),panel('Comments',[('Resolved','Check the contact number before sending.'),('Review','Ready for approval')]))
    if app=='terminal':
        return bar(dots+'　　 ▸　 workspace — shell　　 ×　　 ＋　⌄','—　 □　 ×','tabs')+main('<pre><small>Session restored　 •　 Local workspace</small>\n<b>workspace ~ $</b> list\nconfig.env　　 docs/　　 src/　　 tests/\n</pre>'+body+'<span class="cursor"></span>')+bar('●　 Connected　　 UTF-8','Shell　　 120 × 38','status')
    if app=='code':
        icons='<div class="icons">▣<br>⌕<br>⑂<br>▷<br>◇</div>'
        side=rail('EXPLORER','<small>PROJECT FILES</small>▸　docs<br>▾　src<br>　　utils.py<br>▸　tests<br>　　.gitignore')
        panel_bottom='<div class="console">PROBLEMS　　 OUTPUT　　 <b>TERMINAL</b>　　 PORTS<pre><b>workspace $</b> run checks\n✓ Configuration loaded\n✓ 12 checks passed\n<b>workspace $</b> ▍</pre></div>'
        return bar('File　 Edit　 Selection　 View　 Go　 Run　 Tools　　　　 ←　 →　　 ⌕　 project','—　 □　 ×','tabs')+main(
            bar('◇　 config.env　×　　 │　　 main.py　　 │　　 README.md','▷　　 ⋯')+'<p><small>project　 ›　 config.env</small></p>'+body+panel_bottom,icons+side)+bar('⑂　 main　　 0 errors','Ln 3, Col 20　　 Spaces: 4　　 UTF-8　　 LF　　 Environment','status')
    raise ValueError(app)

