import streamlit as st,pandas as pd,time,plotly.graph_objects as go
from engine.xer_reader import XERReader
from engine.cost import merge
from engine.cpm import CPMEngine
from engine.optimizer import CrashOptimizer
from engine.report import steps_df
st.set_page_config(page_title="Primavera Crash Engine V4",page_icon="⚡",layout="wide")
st.markdown("""<style>
.stApp{background:radial-gradient(circle at 15% 0%,#17220f,#050606 45%);color:#f2f4ee}
.hero{padding:30px;border:1px solid #303b2c;border-radius:22px;background:#0c110c;margin-bottom:20px}
.hero h1{font-size:48px;margin:5px 0;color:#e6ff72}.card{padding:18px;border:1px solid #293326;border-radius:16px;background:#10160f}.k{font-size:30px;font-weight:800;color:#dfff67}.s{font-size:11px;letter-spacing:1.5px;color:#929c90}
</style>""",unsafe_allow_html=True)
st.markdown('<div class="hero"><div class="s">V4 • PRIMAVERA DECISION SUPPORT</div><h1>CRASH THE SCHEDULE.</h1><div>Editable XER data • XER-aware costs • CPM • Time–Cost Optimization • Live simulation</div></div>',unsafe_allow_html=True)
if "a" not in st.session_state: st.session_state.a=None
if "r" not in st.session_state: st.session_state.r=None
if "m" not in st.session_state: st.session_state.m=None
if "res" not in st.session_state: st.session_state.res=None
with st.sidebar:
    st.header("CONTROL DECK")
    xf=st.file_uploader("Primavera XER",type=["xer"])
    cf=st.file_uploader("Optional crash/cost CSV or XLSX",type=["csv","xlsx"])
    inc=st.selectbox("Crash increment",["1 hour","2 hours","4 hours","0.5 day","1 day"])
    inc_hr={"1 hour":1,"2 hours":2,"4 hours":4,"0.5 day":4,"1 day":8}[inc]
    indirect=st.number_input("Indirect cost / working day",0.0,step=1000.0)
    target=st.number_input("Target duration (days)",1.0,value=30.0)
    budget=st.number_input("Crash budget (0 = unlimited)",0.0,step=10000.0)
    speed=st.slider("Animation speed",.05,1.,.15)
if xf:
    r=XERReader(xf.getvalue());a=r.activities();rels=r.relationships()
    ext=None
    if cf:ext=pd.read_csv(cf) if cf.name.endswith(".csv") else pd.read_excel(cf)
    st.session_state.a=a;st.session_state.r=rels;st.session_state.m=merge(a,ext)
if st.session_state.a is None:
    st.info("Upload a .XER to begin.");st.stop()
a=st.session_state.a.copy();rels=st.session_state.r.copy();m=st.session_state.m.copy()
c=CPMEngine(a,rels);base,bd,crit,paths=c.run()
q=st.columns(4)
for x,l,v in zip(q,["ACTIVITIES","RELATIONSHIPS","XER COSTS","CRASH MODELS"],[len(a),len(rels),int(m.normal_cost.notna().sum()),int(m.crash_duration_hr.notna().sum())]):
    x.markdown(f'<div class="card"><div class="s">{l}</div><div class="k">{v}</div></div>',unsafe_allow_html=True)
t1,t2,t3,t4=st.tabs(["DATA WORKSPACE","CPM","LIVE OPTIMIZATION","RESULTS"])
with t1:
    st.subheader("Editable Activity Data")
    ae=st.data_editor(a,use_container_width=True,num_rows="dynamic")
    if st.button("Apply Activity Edits"):
        st.session_state.a=ae.copy();st.session_state.m=merge(ae,m);st.rerun()
    st.subheader("Editable Cost / Crash Model")
    me=st.data_editor(m,use_container_width=True,num_rows="dynamic")
    if st.button("Apply Cost & Crash Edits"):
        st.session_state.m=me.copy();st.success("Overrides applied.")
    st.download_button("Export Model",m.to_csv(index=False),"v4_project_model.csv")
with t2:
    st.metric("Baseline duration",f"{bd/8:.2f} working days")
    st.metric("Critical activities",len(crit))
    st.dataframe(base,use_container_width=True)
    if crit:st.code(" → ".join(crit))
with t3:
    st.write("Each candidate crash is trialled, CPM is recalculated, and the move is accepted only if overall project finish improves.")
    if st.button("▶ START V4 CRASH SIMULATION",type="primary",use_container_width=True):
        o=CrashOptimizer(a,rels,m,target*8,indirect,inc_hr,None if budget==0 else budget)
        with st.status("ENGINE RUNNING…",expanded=True) as s:
            st.write("Reading model…");time.sleep(speed)
            st.write("Running baseline CPM…");time.sleep(speed)
            st.write("Ranking feasible critical activities…");time.sleep(speed)
            res=o.run();st.session_state.res=res
            s.update(label="OPTIMIZATION COMPLETE",state="complete")
        x,ini,fin,steps,critf=res
        ph=st.empty();bar=st.progress(0)
        for i,z in enumerate(steps):
            ph.markdown(f'<div class="card"><div class="s">ITERATION {z.iteration}</div><h2>⚡ {z.activity_id}</h2><p>{z.before_hr/8:.2f}d → {z.after_hr/8:.2f}d &nbsp; | &nbsp; Project {z.project_before_hr/8:.2f}d → {z.project_after_hr/8:.2f}d</p><p>Cost slope ₹{z.slope:,.2f}/hr • Crash ₹{z.incremental_cost:,.2f} • Indirect saving ₹{z.indirect_saving:,.2f}</p><b>CPM RE-CALCULATED ✓</b></div>',unsafe_allow_html=True)
            bar.progress((i+1)/max(1,len(steps)));time.sleep(speed)
        st.success(f"{len(steps)} accepted crash moves.")
with t4:
    if not st.session_state.res:st.info("Run the optimizer first.")
    else:
        x,ini,fin,steps,critf=st.session_state.res;sd=steps_df(steps)
        spend=float(x.crash_spend.sum());direct=float(x.normal_cost.fillna(0).sum())
        before=direct+ini/8*indirect;after=direct+spend+fin/8*indirect
        a1,a2,a3,a4=st.columns(4)
        for col,label,val in zip([a1,a2,a3,a4],["BEFORE (d)","AFTER (d)","TIME SAVED (d)","NET COST CHANGE"],[ini/8,fin/8,(ini-fin)/8,after-before]):
            col.markdown(f'<div class="card"><div class="s">{label}</div><div class="k">{val:,.2f}</div></div>',unsafe_allow_html=True)
        if len(sd):
            fig=go.Figure(go.Scatter(x=[ini/8]+sd.project_after_hr.tolist(),y=[before]+[direct+sd.incremental_cost.cumsum().iloc[i]+v/8*indirect for i,v in enumerate(sd.project_after_hr)],mode="lines+markers"))
            fig.update_layout(template="plotly_dark",xaxis_title="Duration (days)",yaxis_title="Total estimated cost")
            st.plotly_chart(fig,use_container_width=True)
        st.subheader("Crash History");st.dataframe(sd,use_container_width=True)
        st.download_button("Download Crash History",sd.to_csv(index=False),"v4_crash_history.csv")
        st.download_button("Download Final Model",x.to_csv(index=False),"v4_final_project_model.csv")
