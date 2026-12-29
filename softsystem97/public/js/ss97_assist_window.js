// Only manage the dedicated window created by this page. Never close another tab.
function ss97AssistWindow(host, verify, notify) {
  let current = null;
  function stop(reason, expected=current) {
    if (!expected || expected!==current) return;
    current=null;
    host.clearTimeout(expected.timer);
    host.clearTimeout(expected.deadline);
    try { expected.win.close(); } catch (_) {}
    notify(reason+" Vérifiez l’arrêt sur le poste dans MeshCentral.");
  }
  async function check(item) {
    if (item!==current) return;
    if (item.win.closed) return stop("Fenêtre fermée ou inaccessible.",item);
    if (!item.started) item.deadline=host.setTimeout(()=>stop("Contrôle sans réponse.",item),7000);
    try {
      const data=await verify(item.args);
      if (item!==current) return;
      if (data?.console!=="https://ss97.test:8443/" || data.ticket!==item.args.ticket_name ||
          data.local_consent_required!==true || !Number.isInteger(data.remaining_seconds) ||
          data.remaining_seconds<=0) throw Error();
      host.clearTimeout(item.deadline);
      if (!item.started) {
        item.started=true;
        item.win.location.replace(data.console);
        notify("Console ouverte. Accord sur le poste requis. Gardez cette page ouverte.");
      }
      item.timer=host.setTimeout(()=>check(item),5000);
      item.deadline=host.setTimeout(()=>stop("Échéance atteinte ou contrôle interrompu.",item),
        Math.min(12000,data.remaining_seconds*1000));
    } catch (_) {stop("Autorisation indisponible ou retirée.",item);}
  }
  host.addEventListener("pagehide",()=>stop("Sortie du portail."));
  return {
    open(args){
      if(current) return notify("Une console est déjà surveillée. Fermez-la avant de continuer.");
      const win=host.open("about:blank","_blank");
      if(!win)return notify("Fenêtre bloquée. Autorisez les fenêtres de ce site puis réessayez.");
      win.opener=null;
      current={win,args};
      return check(current);
    },
    stop(){stop("Fermeture de la console demandée.");},
    running(){return Boolean(current);},
    matches(id){return current?.args.session_id===id;}
  };
}
if (typeof module!=="undefined" && module.exports) module.exports=ss97AssistWindow;
