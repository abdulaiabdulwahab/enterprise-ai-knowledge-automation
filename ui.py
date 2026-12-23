import os,httpx,streamlit as st
st.set_page_config(page_title='Employee desk')
st.title('Employee desk')
key=st.sidebar.text_input('Lab access key',type='password')
if not key: st.stop()
if st.session_state.get('identity')!=key:
    st.session_state.identity=key
    st.session_state.history=[]
def api(path,body=None):
    try:
        r=httpx.request('POST' if body is not None else 'GET',
            os.getenv('API','http://127.0.0.1:8000')+path,headers={'X-Key':key},json=body,timeout=85)
        if r.is_error:
            st.error(str(r.json()['detail']))
            st.stop()
        return r.json()
    except httpx.HTTPError:
        st.error('Cannot reach the API. Refresh records before retrying.')
        st.stop()

tab=st.radio('View',['Assistant','Requests','Manager metrics'],horizontal=True)
if tab=='Assistant':
    for q,a in st.session_state.history:
        st.chat_message('user').text(q)
        st.chat_message('assistant').write(a)
    if q:=st.chat_input('Ask about policy or request a service'):
        a=api('/ask',{'text':q})
        st.session_state.history=(st.session_state.history+[(q,a)])[-6:]
        st.rerun()
    st.caption('Review drafts in Requests. Only confirmed requests are submitted.')
elif tab=='Requests':
    st.button('Refresh')
    st.caption("Employees confirm or cancel their drafts. Only managers can approve or reject pending items. The API checks every decision.")
    for row in api('/records'):
        st.json(row)
        for cmd in {'draft':['confirm','cancel'],'pending':['approve','reject']}.get(row['state'],[]):
            if st.button(cmd,key=cmd+row['id']):
                api('/records/'+row['id']+'/'+cmd,{})
                st.rerun()
else:
    d=api('/metrics')
    st.caption('Mode · '+d['mode'])
    for col,k in zip(st.columns(3),['calls','tokens','estimated_usd']):
        col.metric(k,d[k] if k!='estimated_usd' else f"${d[k]:.7f}")
    for k in ['usage','credits','workflow','audit']:
        st.subheader(k.title())
        st.dataframe(d[k])
