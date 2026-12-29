// Improve dim text on solid website surfaces, including late-rendered content.
(() => {
  const rgb = s => /^rgba?\(/.test(s) ? s.match(/[\d.]+/g).map(Number) : null;
  const lum = c => c.slice(0,3).reduce((sum,v,i) => {
    const n=v/255;
    return sum+[.2126,.7152,.0722][i]*(n<=.04045?n/12.92:((n+.055)/1.055)**2.4);
  },0);
  const over = (a,b) => b.map((v,i)=>v+(a[i]-v)*(a[3]??1));
  function refresh() {
    const cache=new WeakMap();
    function bg(e) {
      if (!e) return [255,255,255];
      if (cache.has(e)) return cache.get(e);
      const s=getComputedStyle(e), c=rgb(s.backgroundColor);
      let value=null;
      if (c && s.backgroundImage==="none") {
        if ((c[3]??1)===1) value=c.slice(0,3);
        else {const parent=bg(e.parentElement); if(parent) value=over(c,parent);}
      }
      cache.set(e,value);
      return value;
    }
    const changes=[];
    document.querySelectorAll("main,main *,header *,footer *,nav *,.modal-content *").forEach(e=>{
      if (!(e instanceof HTMLElement) || e.matches("script,style,noscript,option") ||
          !Array.from(e.childNodes).some(n=>n.nodeType===3 && n.data.trim()) ||
          !e.getClientRects().length) return;
      const back=bg(e);
      if (!back) return;
      const s=getComputedStyle(e), ink=rgb(s.webkitTextFillColor)||rgb(s.color);
      if(!ink || ink[3]===0) return;
      const a=lum(back), b=lum(over(ink,back));
      if ((Math.max(a,b)+.05)/(Math.min(a,b)+.05)<4.5)
        changes.push([e,a>.179?"dark":"light"]);
    });
    for(const [e,color] of changes) e.dataset.ss97Ink=color;
  }
  let timer;
  function schedule(){ clearTimeout(timer); timer=setTimeout(refresh,100); }
  function start(){
    new MutationObserver(schedule).observe(document.body,{childList:true,subtree:true,
      attributes:true,attributeFilter:["hidden","open","class","data-theme"]});
    window.addEventListener("resize",schedule);
    window.addEventListener("load",schedule);
    refresh();
  }
  if(document.readyState==="loading") document.addEventListener("DOMContentLoaded",start);
  else start();
})();
