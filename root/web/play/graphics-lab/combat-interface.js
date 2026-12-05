import {mockView, options, candidates, sequence, applyCue} from "./mock-battle.js";

export function createCombat({begin, interrupt, onView, redraw, superOffered}) {
  const panel=document.querySelector("#combat-context");
  const markers=document.querySelector("#battle-markers");
  const commands=["Attack","Defend","Heal","Items"];
  let formation, view, phase, command, target, hovered, captured, pressed=new Set();
  let feedback=[], markerKey="", priorFocus;
  const markerNodes=new Map();
  const actions=new WeakMap();

  const el=(tag,text,css)=>{
    const node=document.createElement(tag);
    if(text) node.textContent=text;
    if(css) node.className=css;
    return node;
  };
  const executionMessage=el("p","","execution-message");
  executionMessage.setAttribute("role","status");
  const interruptButton=el("button","Interrupt","battle-back");
  interruptButton.type="button";
  actions.set(interruptButton,backward);

  function choice(label,id,fn,{disabled=false,note="",badge="",row=0,col=0}={}) {
    const node=el("button","","battle-choice");
    node.type="button";
    node.dataset.choice=id;
    node.dataset.row=row;
    node.dataset.col=col;
    node.disabled=disabled;
    if(badge) node.append(el("span",badge,"target-number"));
    node.append(el("span",label,"choice-title"));
    if(note) node.append(el("small",note));
    actions.set(node,fn);
    return node;
  }
  function title(label, back) {
    const header=el("div","","battle-label");
    header.append(el("h2",label));
    if(back) {
      const control=el("button","Back","battle-back");
      control.type="button";
      actions.set(control,backward);
      header.append(control);
    }
    return header;
  }
  function navGrid(css){return el("div","",css);}
  function focus(id) {
    const buttons=[...panel.querySelectorAll("[data-choice]:enabled")];
    const button=buttons.find(node=>node.dataset.choice===id) ?? buttons[0];
    (button ?? document.querySelector("#reset-fixture")).focus({preventScroll:true});
  }

  function startCommand(name) {
    command=name.toLowerCase();
    target=null;
    hovered=null;
    if(command==="defend") {
      target=view.activeActor;
      run(options.defend[0], "commands");
      return;
    }
    const available=candidates(view,command).filter(actor=>!actor.unavailable);
    if(command==="items" || (command==="heal" && available.length===1)) {
      target=command==="items"?view.activeActor:available[0].id;
      show("abilities");
      return;
    }
    show("targeting");
  }

  function show(next,restore) {
    phase=next;
    panel.dataset.phase=next;
    panel.replaceChildren();
    if(phase==="commands") drawCommands();
    if(phase==="targeting") drawTargets();
    if(phase==="abilities") drawAbilities();
    redraw();
    if(restore!==false) focus(restore);
  }

  function drawCommands() {
    panel.append(title("Commands"));
    const group=navGrid("command-grid");
    commands.forEach((label,col)=>group.append(choice(label,label.toLowerCase(),()=>startCommand(label),
      {col,disabled:view.actors.filter(a=>a.faction==="enemy").every(a=>a.hp===0)})));
    panel.append(group);
  }

  function drawTargets() {
    panel.append(title(command==="heal"?"Select an ally":"Select a target",true));
    const group=navGrid("command-grid");
    candidates(view,command).forEach((actor,index)=>{
      const b=choice(actor.name===actor.shortName || actor.key==="goblin" ? actor.shortName : actor.name,actor.id,()=>{
        target=actor.id;
        hovered=null;
        show("abilities");
      },{col:index,badge:String(index+1),disabled:actor.unavailable,note:actor.unavailable?"Unavailable":""});
      if(!actor.unavailable)b.dataset.previewActor=actor.id;
      group.append(b);
    });
    panel.append(group);
  }

  function details(actor,id) {
    const card=el("article","","battle-detail");
    card.id=id;
    card.dataset.actor=actor.id;
    card.append(el("h3",actor.name));
    const resources=el("div","","detail-resources");
    for(const key of ["hp","mp"]) {
      if(actor[key]===undefined) continue;
      const max=key==="hp"?actor.maxHp:actor.maxMp;
      const row=el("div","","detail-meter");
      row.dataset.resource=key;
      row.append(el("span",key.toUpperCase()+" "+actor[key]+"/"+max));
      const gauge=el("meter");
      gauge.min=0;gauge.max=max;gauge.value=actor[key];
      gauge.setAttribute("aria-label",actor.name+" "+key.toUpperCase());
      row.append(gauge);
      resources.append(row);
    }
    card.append(resources);
    if(actor.status)card.append(el("small",actor.status,"battle-status"));
    return card;
  }

  function drawAbilities() {
    panel.append(title(command==="items"?"Items":"Abilities",true));
    const split=el("div","","ability-split");
    const left=el("div","","ability-options");
    const grid=navGrid("ability-grid");
    const lead=view.actors.find(a=>a.id===view.activeActor);
    const available=command==="attack"&&view.superActive? options.super : options[command];
    available.forEach((ability,index)=>{
      const unavailable=ability.mockMp>lead.mp;
      grid.append(choice(ability.name,ability.id,()=>run(ability,"abilities"),
        {disabled:ability.disabled||unavailable,note:unavailable?"Insufficient mock MP":ability.note,row:Math.floor(index/2),col:index%2}));
    });
    const superRow=el("div","","super-control");
    const gauge=el("meter");
    gauge.max=100;gauge.value=view.superValue;
    gauge.setAttribute("aria-label","Super gauge");
    gauge.dataset.resource="super";
    superRow.append(el("span","Super "+view.superValue+"/100"),gauge,choice("Activate Super","activate-super",()=>{
      if(!view.activationOffered||view.superActive)return;
      view.superActive=true;
      show("abilities");
    },{row:Math.ceil(available.length/2),disabled:!view.activationOffered||view.superActive||command!=="attack"}));
    left.append(grid,superRow);
    const right=el("div","","detail-split");
    right.append(details(lead,"active-detail"),
      details(view.actors.find(a=>a.id===target),"target-detail"));
    split.append(left,right);
    panel.append(split);
  }

  function backward() {
    if(phase==="execution") {
      interrupt();
      feedback=[];
      show(captured.phase,captured.focus);
    } else if(phase==="abilities" && (command==="attack" || (command==="heal" && candidates(view,"heal").filter(a=>!a.unavailable).length>1))) {
      const previous=target;
      hovered=target;
      target=null;
      show("targeting",previous);
    } else if(phase==="targeting"||phase==="abilities") {
      const previous=command;
      target=hovered=null;
      show("commands",previous);
    }
  }

  function run(ability,origin) {
    if(ability.disabled||phase==="execution")return;
    captured={phase:origin,focus:origin==="commands"?command:ability.id};
    feedback=[];
    phase="execution";
    panel.dataset.phase=phase;
    panel.replaceChildren();
    executionMessage.textContent="Preparing "+ability.name+"…";
    panel.append(executionMessage,interruptButton);
    interruptButton.focus({preventScroll:true});
    begin(sequence(view,formation,ability.id,target),{
      ready(){executionMessage.textContent=ability.name;},
      cue(cue){
        feedback=applyCue(view,cue);
        executionMessage.textContent=cue.text;
        if(feedback.length)executionMessage.append(el("span"," "+feedback.map(item=>item.text).join(", "),"visually-hidden"));
        onView(view);
        return feedback;
      },
      complete(){
        feedback=[];
        target=hovered=null;
        show("commands",command);
      },
      failed(){
        feedback=[];
        show(captured.phase,captured.focus);
        const notice=el("p","Animation artwork could not load.","execution-message");
        notice.setAttribute("role","status");
        panel.append(notice);
      },
    });
    redraw();
  }

  function directional(key) {
    const choices=[...panel.querySelectorAll("[data-choice]:enabled")];
    const current=choices.indexOf(document.activeElement);
    if(current<0){focus();return;}
    let next;
    if(key==="ArrowLeft"||key==="ArrowRight") {
      next=choices[(current+(key==="ArrowRight"?1:choices.length-1))%choices.length];
    } else {
      const node=choices[current];
      const row=Number(node.dataset.row);
      const col=Number(node.dataset.col);
      const forward=key==="ArrowDown";
      const inDirection=choices.filter(other=>forward?Number(other.dataset.row)>row:Number(other.dataset.row)<row);
      inDirection.sort((a,b)=>Math.abs(Number(a.dataset.row)-row)-Math.abs(Number(b.dataset.row)-row)
        || Math.abs(Number(a.dataset.col)-col)-Math.abs(Number(b.dataset.col)-col));
      next=inDirection[0];
    }
    next?.focus({preventScroll:true});
  }

  panel.addEventListener("click",event=>{
    const button=event.target.closest("button");
    if(button && !button.disabled && panel.contains(button))actions.get(button)?.();
  });

  function previewTarget(event) {
    const button=event.target.closest("[data-preview-actor]");
    if(!button || button.disabled || button.dataset.previewActor===hovered)return;
    hovered=button.dataset.previewActor;
    redraw();
  }
  panel.addEventListener("focusin",previewTarget);
  panel.addEventListener("pointerover",previewTarget);

  panel.addEventListener("keydown",event=>{
    if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Escape"].includes(event.key))return;
    event.preventDefault();
    if(event.key==="Escape")backward();else directional(event.key);
  });

  function pollGamepad() {
    const pad=[...(navigator.getGamepads?.() ?? [])].find(candidate=>candidate?.mapping==="standard");
    const down=new Set();
    if(pad) {
      const actions={12:"ArrowUp",13:"ArrowDown",14:"ArrowLeft",15:"ArrowRight",1:"Escape",0:"Enter"};
      for(const [button,key] of Object.entries(actions)) {
        if(!pad.buttons[button]?.pressed)continue;
        down.add(key);
        if(pressed.has(key))continue;
        if(key==="Escape")backward();
        else if(key==="Enter"){
          if(panel.contains(document.activeElement))document.activeElement.click();else focus();
        } else directional(key);
      }
    }
    pressed=down;
  }

  function paintMarkers(actors) {
    const choices=phase==="targeting"||phase==="abilities"||phase==="execution"
      ? candidates(view,command).filter(actor=>!actor.unavailable) : [];
    const positions=phase==="targeting"||phase==="abilities"||phase==="execution"
      ? candidates(view,command).map(actor=>actor.id) : [];
    const byId=new Map(actors.map(actor=>[actor.id,actor.anchor]));
    const active=[];
    for(const actor of choices) {
      if(!byId.has(actor.id) || (phase!=="targeting"&&actor.id!==target))continue;
      active.push({id:actor.id,anchor:byId.get(actor.id),text:String(positions.indexOf(actor.id)+1),
        mark:actor.id===(target??hovered),type:actor.faction});
    }
    for(const [index,item] of feedback.entries()) {
      if(!byId.has(item.actor))continue;
      active.push({id:"feedback-"+index,anchor:byId.get(item.actor),text:item.text,type:"feedback"});
    }
    const key=JSON.stringify(active);
    if(key===markerKey)return;
    markerKey=key;
    const shown=new Set();
    for(const item of active) {
      let node=markerNodes.get(item.id);
      if(!node){
        node=el("span","","battle-marker");
        markerNodes.set(item.id,node);
        markers.append(node);
      }
      shown.add(item.id);
      node.dataset.actor=item.id;
      node.dataset.type=item.type;
      node.dataset.selected=Boolean(item.mark);
      node.textContent=item.text;
      node.style.left=item.anchor[0]/19.2+"%";
      node.style.top=item.anchor[1]/10.8+"%";
    }
    for(const [id,node] of markerNodes)if(!shown.has(id)){node.remove();markerNodes.delete(id);}
  }

  return {
    reset(id) {
      formation=id;
      view=mockView(id,superOffered);
      command=target=hovered=null;
      feedback=[];
      onView(view);
      show("commands",false);
    },
    paintMarkers(actors) {if(view)paintMarkers(actors);},
    pollGamepad,
    cancelForSceneChange() { if(phase==="execution")backward(); },
    setBusy(busy, restore=false) {
      if(busy && !panel.inert) priorFocus=panel.contains(document.activeElement) ? document.activeElement.dataset.choice : undefined;
      panel.inert=busy;
      if(!busy && restore && priorFocus)focus(priorFocus);
      if(!busy)priorFocus=undefined;
    },
    dispose() {
      if(panel.contains(document.activeElement))document.activeElement.blur();
      markers.replaceChildren();
      markerNodes.clear();
      markerKey="";
      panel.replaceChildren();
      panel.inert=false;
      delete panel.dataset.phase;
      formation=view=phase=command=target=hovered=captured=priorFocus=undefined;
      feedback=[];
      executionMessage.textContent="";
      pressed.clear();
    },
  };
}

