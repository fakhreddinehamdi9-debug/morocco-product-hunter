import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from pytrends.request import TrendReq
import plotly.express as px
import io, re, time

st.set_page_config(page_title="Morocco Product Hunter", page_icon="🇲🇦", layout="wide")

st.title("🇲🇦 Morocco Product Hunter")
st.caption("اكتشاف فرص المنتجات للسوق المغربي — بيانات موثقة، بلا أرقام مبيعات مخترعة")

st.info(
    "هذه النسخة تجمع أفكار المنتجات تلقائياً من اقتراحات Google Trends وتفحص اهتمام البحث "
    "عندما تكون الخدمة متاحة. أسعار المنافسين وتكاليف الموردين تحتاج مصادر موثوقة أو ملف بيانات "
    "تقوم برفعه. مؤشر Trends نسبي وليس حجم مبيعات أو عدد عمليات بحث."
)

SEEDS = {
    "المنزل والتنظيم": ["تنظيم المطبخ", "رفوف التخزين", "منظم الملابس", "إضاءة المنزل"],
    "الأطفال والأمهات": ["ألعاب تعليمية للأطفال", "مستلزمات الرضع", "حقيبة الأم والطفل"],
    "الجمال والعناية": ["العناية بالشعر", "العناية بالبشرة", "أدوات تصفيف الشعر"],
    "الحيوانات الأليفة": ["ألعاب القطط", "سرير القطط", "مستلزمات الكلاب"],
    "السيارات": ["إكسسوارات السيارات", "منظم السيارة", "كاميرا السيارة"],
    "الرياضة واللياقة": ["معدات رياضية منزلية", "يوغا", "قنينة ماء رياضية"],
    "الإلكترونيات والإكسسوارات": ["إكسسوارات الهاتف", "حامل الهاتف", "سماعات بلوتوث"],
    "المطبخ": ["أدوات المطبخ", "قوالب الحلويات", "أجهزة المطبخ الصغيرة"],
}

def clean_terms(values):
    out=[]
    for x in values:
        if isinstance(x,str):
            x=re.sub(r"\s+"," ",x).strip()
            if x and x not in out: out.append(x)
    return out

@st.cache_data(ttl=3600, show_spinner=False)
def discover_suggestions(seed, geo="MA"):
    pytrends=TrendReq(hl="fr-MA", tz=0, timeout=(10,25), retries=1, backoff_factor=0.2)
    result=pytrends.suggestions(keyword=seed)
    terms=[]
    for item in result or []:
        title=item.get("title","")
        if title and title.lower()!=seed.lower():
            terms.append(title)
    return clean_terms(terms)

@st.cache_data(ttl=3600, show_spinner=False)
def get_interest(terms, timeframe="today 12-m"):
    pytrends=TrendReq(hl="fr-MA", tz=0, timeout=(10,25), retries=1, backoff_factor=0.2)
    frames=[]
    # Google Trends supports up to five terms per request
    for i in range(0,len(terms),5):
        batch=terms[i:i+5]
        pytrends.build_payload(batch, cat=0, timeframe=timeframe, geo="MA", gprop="")
        df=pytrends.interest_over_time()
        if not df.empty:
            for term in batch:
                if term in df.columns:
                    s=df[term]
                    frames.append({"product_idea":term,"average_interest":round(float(s.mean()),1),
                                   "latest_interest":int(s.iloc[-1]),"peak_interest":int(s.max()),
                                   "observations":int(s.count()),"source":"Google Trends",
                                   "checked_at_utc":datetime.now(timezone.utc).isoformat()})
        time.sleep(1.2)
    return pd.DataFrame(frames)

with st.sidebar:
    st.header("إعدادات البحث")
    category=st.selectbox("الفئة",["كل الفئات"]+list(SEEDS.keys()))
    timeframe=st.selectbox("الفترة الزمنية",["today 3-m","today 12-m","today 5-y"],index=1,
                           format_func=lambda x: {"today 3-m":"آخر 3 أشهر","today 12-m":"آخر 12 شهر","today 5-y":"آخر 5 سنوات"}[x])
    max_seeds=st.slider("عدد أفكار البداية",1,8,4)
    run=st.button("ابدأ اكتشاف المنتجات",type="primary",use_container_width=True)

tab1,tab2,tab3,tab4=st.tabs(["اكتشاف الفرص","تحليل الاهتمام","بيانات الأسعار والتكاليف","منهجية ومصادر"])

if run:
    selected = SEEDS if category=="كل الفئات" else {category:SEEDS[category]}
    seeds=[]
    for cat, vals in selected.items():
        seeds += [(cat,x) for x in vals[:max_seeds]]
    all_terms=[]
    errors=[]
    progress=st.progress(0)
    status=st.empty()
    for i,(cat,seed) in enumerate(seeds):
        status.write(f"كنقلب على أفكار مرتبطة بـ: {seed}")
        try:
            suggestions=discover_suggestions(seed)
            all_terms += [(cat,t) for t in suggestions[:8]]
        except Exception as e:
            errors.append(f"{seed}: {str(e)[:180]}")
        progress.progress((i+1)/len(seeds))
    unique={}
    for cat,t in all_terms:
        unique.setdefault(t,cat)
    discovered=list(unique.items())
    st.session_state["discovered"]=discovered
    st.session_state["discovery_errors"]=errors
    status.success(f"تم العثور على {len(discovered)} فكرة مقترحة من اقتراحات البحث.")
    if errors:
        st.warning("بعض طلبات الاقتراحات لم تنجح. قد يكون السبب تقييد مؤقت من Google Trends أو الاتصال.")

with tab1:
    st.subheader("أفكار المنتجات المكتشفة")
    discovered=st.session_state.get("discovered",[])
    if discovered:
        df=pd.DataFrame([{"الفئة":c,"فكرة المنتج":t,"مصدر الفكرة":"اقتراحات Google Trends"} for t,c in discovered])
        st.dataframe(df,use_container_width=True,hide_index=True)
        st.download_button("تحميل الأفكار CSV",df.to_csv(index=False).encode("utf-8-sig"),"morocco_product_ideas.csv","text/csv")
    else:
        st.write("اختار الفئة من القائمة الجانبية ثم اضغط «ابدأ اكتشاف المنتجات».")
    errs=st.session_state.get("discovery_errors",[])
    if errs:
        with st.expander("تفاصيل الطلبات التي لم تنجح"):
            st.write("\n".join(errs))

with tab2:
    st.subheader("قياس اهتمام البحث في المغرب")
    discovered=st.session_state.get("discovered",[])
    if not discovered:
        st.write("ابدأ الاكتشاف أولاً.")
    else:
        choices=[t for c,t in discovered]
        chosen=st.multiselect("اختار حتى 20 فكرة لمقارنة الاهتمام",choices,default=choices[:5],max_selections=20)
        if st.button("حلل اهتمام البحث",disabled=not chosen):
            try:
                with st.spinner("كنحلل بيانات Google Trends..."):
                    trend_df=get_interest(chosen,timeframe)
                if trend_df.empty:
                    st.warning("لم ترجع Google Trends بيانات لهذه الكلمات. جرّب كلمات أخرى أو فترة مختلفة.")
                else:
                    st.session_state["trend_df"]=trend_df
                    st.dataframe(trend_df,use_container_width=True,hide_index=True)
                    chart=px.bar(trend_df.sort_values("average_interest",ascending=False),x="product_idea",y="average_interest",
                                 title="متوسط مؤشر الاهتمام النسبي")
                    st.plotly_chart(chart,use_container_width=True)
                    st.download_button("تحميل نتائج Trends CSV",trend_df.to_csv(index=False).encode("utf-8-sig"),
                                       "morocco_google_trends.csv","text/csv")
            except Exception as e:
                st.error(f"تعذر جلب Trends حالياً: {e}")
        if "trend_df" in st.session_state:
            st.caption("المؤشر من 0 إلى 100 داخل المقارنة والفترة المختارة. لا يمثل عدد الباحثين ولا المبيعات.")

with tab3:
    st.subheader("أسعار السوق وتكاليف التوريد")
    st.write("ارفع ملف CSV أو Excel فيه ملاحظات الأسعار التي جمعتها من موردين أو متاجر. التطبيق لا يخترع الأسعار.")
    template=pd.DataFrame(columns=["product_idea","source_name","source_url","observed_price_mad","supplier_cost_mad","shipping_mad","other_cost_mad","observed_date"])
    st.download_button("تحميل نموذج CSV فارغ",template.to_csv(index=False).encode("utf-8-sig"),"price_cost_template.csv","text/csv")
    uploaded=st.file_uploader("رفع CSV أو Excel",type=["csv","xlsx"])
    if uploaded:
        try:
            data=pd.read_csv(uploaded) if uploaded.name.endswith(".csv") else pd.read_excel(uploaded)
            required=["product_idea","observed_price_mad","supplier_cost_mad"]
            missing=[c for c in required if c not in data.columns]
            if missing:
                st.error("الأعمدة الناقصة: "+", ".join(missing))
            else:
                for c in ["observed_price_mad","supplier_cost_mad","shipping_mad","other_cost_mad"]:
                    if c not in data: data[c]=0
                    data[c]=pd.to_numeric(data[c],errors="coerce")
                data["estimated_gross_profit_mad"]=data["observed_price_mad"]-data["supplier_cost_mad"]-data["shipping_mad"].fillna(0)-data["other_cost_mad"].fillna(0)
                data["estimated_gross_margin_pct"]=np.where(data["observed_price_mad"]>0,100*data["estimated_gross_profit_mad"]/data["observed_price_mad"],np.nan)
                st.dataframe(data,use_container_width=True,hide_index=True)
                st.download_button("تحميل التحليل",data.to_csv(index=False).encode("utf-8-sig"),"price_margin_analysis.csv","text/csv")
                st.caption("هذا هامش إجمالي تقديري قبل الضرائب والإرجاع والإعلانات والعمولات والتكاليف غير المدخلة.")
        except Exception as e:
            st.error(f"تعذر قراءة الملف: {e}")

with tab4:
    st.subheader("كيفاش كيخدم النظام؟")
    st.markdown("""
- **اكتشاف الأفكار:** اقتراحات كلمات مرتبطة بمنتجات من Google Trends.
- **اهتمام البحث:** مؤشر Google Trends النسبي للسوق المغربي (MA)، وليس حجم البحث المطلق.
- **الأسعار والتكاليف:** تعتمد على بيانات ترفعها أنت أو مصادر مصرح بها.
- **لا يوجد ادعاء بالمبيعات:** لا نعتبر الاهتمام أو التقييمات دليلاً على المبيعات.
- **المصادر:** Google Trends عبر مكتبة غير رسمية `pytrends`؛ قد تتغير أو تتوقف أو تفرض قيوداً. ليست Google Trends API رسمية.
- **الخصوصية:** لا تضع كلمات مرور أو مفاتيح API في ملفات CSV أو المستودع.
""")
    st.markdown("[Google Trends](https://trends.google.com/trends/) · [Streamlit Community Cloud](https://share.streamlit.io/)")

st.divider()
st.caption("Morocco Product Hunter — نسخة أولى قابلة للتشغيل. يلزم اختبار الاتصال والقيود قبل اعتماد نتائجها تجارياً.")
