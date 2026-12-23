import json,os,httpx,streamlit as st
st.set_page_config(page_title='Employee desk')
st.title('Employee desk')
key=st.sidebar.text_input('Lab access key',type='password')
if not key: st.stop()
if st.session_state.get('identity')!=key:
    st.session_state.upload_seq=st.session_state.get("upload_seq",0)+1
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

tab=st.radio('View',['Assistant','Documents','Requests','Manager metrics'],horizontal=True)
if tab=='Assistant':
    for q,a in st.session_state.history:
        st.chat_message('user').text(q)
        st.chat_message('assistant').write(a)
    if q:=st.chat_input('Ask about policy or request a service'):
        a=api('/ask',{'text':q})
        st.session_state.history=(st.session_state.history+[(q,a)])[-6:]
        st.rerun()
    st.caption('Review drafts in Requests. Only confirmed requests are submitted.')
elif tab=='Documents':
    st.subheader('Submit an invoice or receipt')
    st.caption('One page · PDF, PNG or JPEG · 4 MiB max. Demo mode accepts only generated samples. Submission sends a request directly to the manager.')
    scan=st.file_uploader('Choose a scan',type=['pdf','png','jpg','jpeg'],key='scan'+str(st.session_state.get('upload_seq',0)))
    if st.button('Submit for review',disabled=scan is None):
        try:
            response=httpx.post(os.getenv('API','http://127.0.0.1:8000')+'/documents',
                headers={'X-Key':key},files={'file':('scan',scan.getvalue())},timeout=180)
            if response.is_error:
                st.error(str(response.json()['detail']))
            else:
                st.success('Submitted. Track the decision in Requests.')
                st.json(response.json())
        except httpx.HTTPError:
            st.error('Check Requests before retrying.')
elif tab=='Requests':
    st.button('Refresh')
    st.caption("Employees confirm or cancel their drafts. Only managers can approve or reject pending items. The API checks every decision.")
    for row in api('/records'):
        if row['kind'].startswith('document_'):
            row['detail']=json.loads(row['detail'])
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
