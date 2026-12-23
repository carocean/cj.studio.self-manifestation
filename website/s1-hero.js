(() => {
  const trigger=document.querySelector('[data-s1-viewer]');
  if(!trigger)return;
  let dialog,frame,openedByPointer=false;
  function restore(){
    document.documentElement.classList.remove('s1-view-open');
    if(frame){frame.remove();frame=null;}
    // Touch/mouse return must not leave the artwork focused. Keyboard users
    // keep their position in the homepage tab order.
    if(openedByPointer)trigger.blur();
    else trigger.focus({preventScroll:true});
  }
  function close(){if(dialog?.open){dialog.close();}else{restore();}}
  trigger.addEventListener('click',event=>{
    openedByPointer=event.detail>0||['mouse','touch','pen'].includes(event.pointerType);
    if(typeof HTMLDialogElement==='undefined'||typeof HTMLDialogElement.prototype.showModal!=='function'){
      location.href=trigger.dataset.s1Viewer;return;
    }
    if(!dialog){
      dialog=document.createElement('dialog');
      dialog.className='s1-view-dialog';
      dialog.setAttribute('aria-label',trigger.getAttribute('aria-label'));
      dialog.addEventListener('close',restore);
      document.body.append(dialog);
    }
    if(dialog.open)return;
    frame=document.createElement('iframe');
    frame.title=trigger.getAttribute('aria-label');
    frame.src=trigger.dataset.s1Viewer;
    dialog.append(frame);
    document.documentElement.classList.add('s1-view-open');
    dialog.showModal();
  });
  window.addEventListener('message',event=>{
    if(frame&&event.origin===location.origin&&event.source===frame.contentWindow&&event.data?.type==='s1-exit')close();
  });
})();
