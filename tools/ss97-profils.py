import os,json,tempfile,collections
from pathlib import Path
from uuid import uuid4
import frappe as f
os.umask(0o077)
s="ss97-test.localhost"
root=Path.home()/"frappe-bench"/"sites"
os.chdir(root)
f.init(site=s)
f.connect()
db=f.db
A="SS97 Technician Application"
P="SS97 Technician Profile"
E="SS97 Technician OS Event"
def check(ok,msg):
    if not ok: raise ValueError(msg)
def single(d,keys):
    vals={str(d.get(k) or "").strip().lower() for k in keys}
    vals.discard("")
    return next(iter(vals)) if len(vals)==1 else ""
def run():
    check(f.local.site==s and db.sql("select database()")[0][0]==f.conf.db_name,"Base différente")
    check(f.conf.get("db_host") in (None,"","localhost","127.0.0.1","::1"),"Base non locale")
    for p in root.glob("*/site_config.json"):
        if p.parent.name!=s:
            check(json.loads(p.read_text()).get("db_name")!=f.conf.db_name,"Base partagée")
    n=db.sql("SELECT COUNT(*) FROM tabToDo t JOIN tabIssue i ON i.name=t.reference_name WHERE t.reference_type='Issue' AND t.status='Open' AND i.status='Closed'")[0][0]
    print("Affectations ouvertes sur tickets fermés",n)
    meta=f.get_meta(A)
    keys={x.fieldname for x in meta.fields}
    links=[x.fieldname for x in meta.fields if x.options=="User" and x.fieldname in ("user","candidate_user","linked_user","technician_user","applicant_user","user_id")]
    emails=["email","email_id","candidate_email","applicant_email","email_address"]
    tracks=["track","technician_type","technician_level","requested_track","specialty","speciality","niveau_technicien"]
    types=["engagement","engagement_type","employment_type","contract_type","technician_type_contract"]
    fields=sorted(keys.intersection(links+emails+tracks+types+["recruitment_status","technician_active"]))
    print("Champs reconnus",fields)
    print("Autres champs possibles",sorted(k for k in keys-set(fields) if k and any(w in k for w in ("user","email","contract","track","technician","special","level","engagement"))))
    rows=f.get_all(A,fields=["name"]+fields,limit_page_length=0)
    count=collections.Counter()
    review=[]
    pool=[]
    users=collections.Counter()
    def note(d,msg):
        count[msg]+=1
        review.append([d["name"],msg])
    for d in rows:
        u=single(d,links)
        mail=single(d,emails)
        for key in {str(d.get(k) or "").strip().lower() for k in links+emails}-{""}: users[key]+=1
        a=d.get("recruitment_status")=="Technicien actif"
        b=str(d.get("technician_active"))=="1"
        if not (a or b): continue
        if a!=b: note(d,"Statuts divergents");continue
        if not u or not mail or u!=mail: note(d,"Lien utilisateur ou email à vérifier");continue
        track={"n2":"L2","l2":"L2","n3":"BANK","bank":"BANK","n4":"CYBER","cyber":"CYBER"}.get(single(d,tracks))
        mode={"freelance":"FREELANCE","employee":"EMPLOYEE","salarié":"EMPLOYEE"}.get(single(d,types))
        if not track or not mode: note(d,"Spécialité ou contrat à préciser");continue
        pool.append((u,d,track,mode))
    print("Dossiers",len(rows),"| Profils avant",db.count(P))
    folder=Path(tempfile.mkdtemp(dir=root/s/"private",prefix="liaison-"))
    print("Dossier privé",folder)
    plan=[]
    for u,d,t,m in sorted(pool,key=lambda x:x[0]):
        if users[u]!=1: note(d,"Doublon");continue
        acc=db.get_value("User",u,["name","email","enabled","user_type"],as_dict=True,for_update=True)
        if not acc or not acc.enabled or acc.user_type!="Website User" or (acc.email or "").lower()!=u:
            note(d,"Compte web à vérifier");continue
        if db.get_value(P,{"candidate_user":u},"name",for_update=True): note(d,"Profil existant");continue
        if set(f.get_roles(u))-{"All","Guest","Website User","Candidat SS97"}:
            note(d,"Rôles à vérifier");continue
        if not db.table_exists(E): note(d,"Journal technique absent");continue
        current=db.get_value(A,d["name"],["name"]+fields,as_dict=True,for_update=True)
        check(current==d,"Candidature modifiée")
        plan.append((d["name"],u,t,m,str(uuid4())))
    (folder/"plan.json").write_text(json.dumps({"revue":review,"creation":plan},ensure_ascii=False,indent=2))
    print("Revue",dict(count),"| Créations prévues",len(plan))
    f.flags.mute_emails=True
    for ref,u,t,m,pid in plan:
        doc=f.get_doc(dict(doctype=P,profile_id=pid,candidate_user=u,track=t,engagement=m,state="APPLIED",applied_at=f.utils.now_datetime())).insert()
        f.get_doc(dict(doctype=E,event_id=str(uuid4()),entity_type="PROFILE",entity_id=doc.name,action="APPLIED",actor=f.session.user,occurred_at=f.utils.now_datetime())).insert()
        check(db.get_value(P,doc.name,"state")=="APPLIED","Etat inattendu")
    db.commit()
    print("Profils créés en attente",len(plan),"| Habilitations accordées 0")
try: run()
except Exception as e:
    db.rollback()
    print("Interruption",type(e).__name__)
    import traceback
    with tempfile.NamedTemporaryFile(mode="w",dir=root/s/"private",prefix="liaison-",suffix=".log",delete=False) as log:
        traceback.print_exc(file=log)
        print("Journal privé",log.name)
    raise SystemExit(1)
finally: f.destroy()
