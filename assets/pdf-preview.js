(()=>{'use strict';
const base=new URL('./pdfjs/',document.currentScript.src);
let modulePromise;
const getModule=()=>modulePromise??=import(new URL('pdf.min.mjs',base).href);
const element=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text)e.textContent=text;return e};
window.mountPDFPreview=async(container,pdfBytes)=>{
 const panel=element('section','pdf-preview'),toolbar=element('div','pdf-toolbar'),title=element('h3','','Dokumentvorschau'),status=element('p','pdf-status','PDF wird angezeigt …');
 panel.setAttribute('aria-label','Vorschau der vorausgefüllten Selbstauskunft');status.setAttribute('role','status');
 const prior=element('button','sa-outline','Zurück'),next=element('button','sa-outline','Weiter'),zoom=element('button','sa-outline','Vergrößern'),pageLabel=element('span','pdf-page-label','');
 for(const b of [prior,next,zoom]){b.type='button';b.disabled=true}
 toolbar.append(prior,pageLabel,next,zoom);
 const screen=element('div','pdf-screen'),canvas=element('canvas');canvas.setAttribute('role','img');screen.append(canvas);
 panel.append(title,toolbar,status,screen);container.append(panel);
 let doc=null,loading=null,renderTask=null,pageNumber=1,busy=false,closed=false,enlarged=false,total=0;
 const close=()=>{closed=true;try{renderTask?.cancel()}catch{};if(loading)loading.destroy().catch(()=>{});panel.remove()};
 const draw=async()=>{
  if(closed||busy)return;busy=true;prior.disabled=next.disabled=zoom.disabled=true;status.textContent='Seite wird geladen …';
  try{
   const page=await doc.getPage(pageNumber);if(closed)return;
   const viewport=page.getViewport({scale:1.75});
   canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
   canvas.setAttribute('aria-label','Original-PDF, Seite '+pageNumber+' von '+total);
   renderTask=page.render({canvas,canvasContext:canvas.getContext('2d',{alpha:false}),viewport,annotationMode:1});
   await renderTask.promise;if(closed)return;
   pageLabel.textContent='Seite '+pageNumber+' / '+total;
   status.textContent='';
   screen.scrollLeft=0;screen.scrollTop=0;
   prior.disabled=pageNumber===1;next.disabled=pageNumber===total;zoom.disabled=false;
  }catch(e){if(!closed)status.textContent='Diese Seite konnte nicht angezeigt werden. Die PDF kann weiterhin heruntergeladen werden.'}
  finally{busy=false}
 };
 prior.onclick=()=>{if(pageNumber>1&&!busy){pageNumber--;draw()}};
 next.onclick=()=>{if(pageNumber<total&&!busy){pageNumber++;draw()}};
 zoom.onclick=()=>{enlarged=!enlarged;screen.classList.toggle('pdf-enlarged',enlarged);zoom.textContent=enlarged?'An Breite anpassen':'Vergrößern';zoom.setAttribute('aria-pressed',String(enlarged))};
 try{
  const lib=await getModule();if(closed)return close;
  lib.GlobalWorkerOptions.workerSrc=new URL('pdf.worker.min.mjs',base).href;
  loading=lib.getDocument({data:pdfBytes.slice(),standardFontDataUrl:new URL('standard_fonts/',base).href,cMapUrl:new URL('cmaps/',base).href,cMapPacked:true,isEvalSupported:false,useWasm:false,disableFontFace:false});
  doc=await loading.promise;if(closed)return close;total=doc.numPages;
  await draw();
 }catch(e){if(!closed)status.textContent='Die Vorschau konnte nicht geladen werden. Die PDF-Datei bleibt über „PDF herunterladen“ verfügbar.'}
 return close;
};
})();
