import {catalog} from "./catalog.mjs";
import {actorLayout, labelStatus, moveOffers, orderedBatch, resultText, sceneViewport, targetChoices} from "./projection.mjs";
import {createClientScene as createScene} from "./presentation_client.mjs";
import {createSceneFeedback, legacyFeedback} from "./scene_feedback.mjs";

export {sceneAvailable, routeSceneAfter, routeSceneForLocation, woodlandExploration} from "./projection.mjs";

const commands = [["Attack","move"],["Defend","defend"],["Heal","heal"],["Items","items"]];
const itemNames = {healing_potion:"Healing Potion",mana_potion:"Mana Potion"};
const pretty = value => labelStatus(value ?? "").replace(/^./, letter=>letter.toUpperCase());

function el(tag, className, text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = text;
  return node;
}

export function mountRouteScene(panel, sceneId, actors = []) {
  const frame = el("div", "woodland-route-scene");
  if (actors.length) frame.classList.add("woodland-exploration-scene");
  const viewport = el("div", "woodland-viewport");
  const heading = panel.querySelector(".panel-heading");
  frame.setAttribute("aria-hidden", "true");
  frame.hidden = true;
  frame.append(viewport);
  heading.after(frame);
  const scene = createScene(viewport, actors, sceneId);
  let active = true;
  const dispose = () => {
    if (!active) return;
    active = false;
    scene.dispose();
    frame.remove();
  };
  const ready = scene.start().then(() => {
    if (active) frame.hidden = false;
    return active;
  }).catch(() => {
    dispose();
    return false;
  });
  return {dispose, ready};
}

export function mountWoodland({host, runtime, eligibility, openingBatch, view, portableCore, portableSurface, onView, onExit, onClassic, onReady, onOptions, onPortableError, onPortableReady, bindUnavailable, showUnavailable}) {
  const actors = actorLayout(eligibility);
  const battleId = eligibility.battle_id;
  const actorIndex = new Map(actors.map(actor=>[actor.instance_id,actor]));
  const names = new Map(actors.map(actor => {
    const character = catalog.actors[actor.content_id];
    const repeated = actors.filter(member=>member.content_id===actor.content_id).length>1;
    return [actor.instance_id, character.label+(repeated?` ${actor.ordinal}`:"")];
  }));
  const name = id => names.get(id) ?? "";
  const viewport = el("div","woodland-viewport");
  const upper = el("div","woodland-upper");
  const markers = el("div","woodland-markers");
  markers.setAttribute("aria-hidden", "true");
  const feedback = el("p","woodland-impact");
  feedback.setAttribute("aria-hidden","true");
  const controls = el("div","woodland-overlay woodland-controls");
  const commandPanel = el("div","woodland-command-panel woodland-battle-panel");
  const commandContent = el("div","woodland-command-content");
  const options = button("Options","options",()=>onOptions());
  options.classList.add("woodland-options-trigger");
  options.setAttribute("aria-label","Options");
  options.setAttribute("aria-haspopup","dialog");
  options.setAttribute("aria-controls","options-dialog");
  commandPanel.append(commandContent,options);
  viewport.append(upper,markers,controls);
  const announcements = el("p","woodland-announcement");
  announcements.setAttribute("role","status");
  announcements.setAttribute("aria-live","polite");
  const field = el("div","woodland-field");
  field.append(viewport);
  host.replaceChildren(field,announcements);
  host.hidden = false;

  const sceneId = catalog.battleScenes[eligibility.route_node_id];
  const scene = createScene(viewport, actors, sceneId);
  let targetRing = null;
  const life = new AbortController();
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const sceneFeedback = createSceneFeedback(viewport, actors,
    portableCore?.feedback ?? legacyFeedback, () => reduced.matches);
  let stage = "loading";
  let current = eligibility;
  let currentView = view;
  let context = null;
  let selected = null;
  let legacyTarget = null;
  let superMode = false;
  const seenBatches = new Set();
  let busy = false;
  let playback = null;
  let notice = "";
  let gamepadFrame;
  let lastButtons = [];
  let portable = null, portableFrame = null;
  if (portableCore && portableSurface) {
    portable = portableSurface(portableCore, {
      snapshotFor: (state, surface) => ({
        screen: "battle", ...surface, ...state, platform: {classic_available: true,
          actor_labels: Object.fromEntries(actors.map(actor => [actor.content_id, catalog.actors[actor.content_id].label])),
          actor_anchors: Object.fromEntries(actors.map(actor => [actor.instance_id, actor.anchor]))},
      }),
      async onCommand(command) {
        if (command?.kind === "battle_options") { onOptions(); return {accepted: true}; }
        if (command?.kind === "battle_classic") { onClassic(currentView); return {accepted: true}; }
        if (command?.kind === "battle_playback") { playback?.abort(); return {accepted: true}; }
        if (command?.kind === "battle_recovery") { await recover(); return {accepted: true}; }
        if (command?.kind === "battle_intent") return await execute({enabled: true, intent: command});
        return {accepted: false};
      },
      onFrame(frame) { portableFrame = frame; renderMarkers(); },
      onError(error) {
        onPortableError?.(error);
        queueMicrotask(fallbackPortable);
      },
    });
    upper.remove(); controls.remove();
    field.setAttribute("data-portable-battle", "");
  }
  function fallbackPortable() {
    if (!isCurrent() || !portable) return;
    portable.dispose(); portable = null; portableFrame = null;
    viewport.append(upper, controls);
    field.removeAttribute("data-portable-battle");
    if (gamepadFrame == null) gamepadFrame = requestAnimationFrame(gamepad);
    render();
  }

  const lookup = id=>current.combatant_states.find(value=>value.instance_id===id);
  const activeName = ()=>name(current.actor_instance_id);
  const isCurrent = ()=>!life.signal.aborted;

  function button(label,key,fn,enabled=true,reason="") {
    const result = el("button","woodland-button");
    result.type = "button";
    result.dataset.choice = key;
    result.append(el("span","woodland-button-label",label));
    if (enabled) result.addEventListener("click", fn);
    else bindUnavailable(result, reason);
    return result;
  }

  function appendResources(node,id,{compact=false,onlySuper=false}={}) {
    const state = lookup(id);
    if (!state) return;
    for (const [metric, label] of [["health","HP"],["mana","MP"],["super","Super"]]) {
      const max = state[metric+"_maximum"];
      if (max == null || max <= 0 || (compact && metric !== "health") ||
          (metric === "super") !== onlySuper) continue;
      const currentValue = state[metric+"_current"];
      const row = el("div","woodland-resource");
      const gauge = el("progress","woodland-"+metric);
      gauge.max=max;gauge.value=currentValue;
      gauge.setAttribute("aria-label",`${name(id)} ${label}`);
      row.append(el("span","",`${label} ${currentValue}/${max}`),gauge);
      node.append(row);
    }
    if (!compact && !onlySuper) {
      const effects = [...state.statuses.map(pretty),
        ...state.effects.map(effect=>pretty(effect.kind)+(effect.value?` ${effect.value}`:""))];
      if (effects.length) node.append(el("p","woodland-effects",effects.join(" · ")));
    }
  }

  function statusCell(title) {
    const region = el("div","woodland-status");
    region.append(el("h3","",title));
    upper.append(region);
    return region;
  }

  function renderStatus() {
    upper.replaceChildren();
    const initiative = statusCell("Turn Order");
    const currentActor = current.initiative?.current_actor_instance_id;
    for (const id of current.initiative?.order_instance_ids ?? []) {
      const label = el("span","woodland-initiative",name(id));
      if (id === currentActor) label.setAttribute("aria-current","true");
      initiative.append(label);
    }
    if (!current.initiative?.order_instance_ids?.length) initiative.append(el("span","","—"));
    if (current.momentum_enabled) {
      const momentum = statusCell("Momentum");
      const control = currentView.momentum?.control_label ?? "Neutral";
      const position = current.momentum_position;
      momentum.append(el("span","",position ? control + " · " + position : control));
    }
    const party = statusCell("Party");
    for (const actor of actors.filter(member=>member.side==="drifter")) {
      const label = el("strong","",name(actor.instance_id));
      if (actor.instance_id===current.actor_instance_id)label.setAttribute("aria-current","true");
      party.append(label);
      appendResources(party,actor.instance_id,{compact:true});
    }
  }

  function contextOffers(action = context) {
    if (action==="move") return moveOffers(current,superMode);
    if (action==="items") return current.offers.filter(({intent}) =>
      ["potion","inventory","escape"].includes(intent.action));
    return current.offers.filter(({intent})=>intent.action===action);
  }

  function contextTargets() {
    const offers = contextOffers();
    if (context==="items" && !offers.some(offer=>offer.enabled)) return [];
    if (context==="move" && !superMode) return targetChoices([...offers,...moveOffers(current,true)]);
    return targetChoices(offers);
  }

  function targetReason(id) {
    const offers = context === "move" && !superMode
      ? [...contextOffers(), ...moveOffers(current, true)] : contextOffers();
    return offers.find(offer => offer.intent.target_instance_id === id)?.disabled_reason
      ?? "target_unavailable";
  }

  function enter(action) {
    context=action;selected=null;legacyTarget=null;
    const offers = contextOffers();
    if (action==="defend"||action==="heal") {
      const offer=offers.find(value=>value.enabled);
      if(offer)void execute(offer);
      return;
    }
    stage = contextTargets().length ? "targeting" : "abilities";
    render();
  }

  function chooseTarget(id) {
    if (busy || stage!=="targeting") return;
    legacyTarget=null;
    selected=id;
    stage="abilities";
    render();
  }

  function goBack() {
    if(busy)return;
    legacyTarget=null;
    if (stage==="abilities" && contextTargets().length) {
      const previous=selected;
      selected=null;stage="targeting";
      render(previous);
      return;
    }
    const from=context;
    selected=null;context=null;superMode=false;stage="commands";
    render(from);
  }

  function renderTargetRing() {
    const ring = portable ? portableFrame?.battle_layout?.target_ring : null;
    const choices = !portable && stage === "targeting" ? contextTargets().filter(target => target.enabled) : [];
    const fallback = choices.find(target => actorIndex.get(target.id)?.side === "enemy") ?? choices[0];
    const id = portable ? ring?.id : stage === "targeting" ? legacyTarget ?? fallback?.id
      : stage === "abilities" ? selected : null;
    const world = viewport.querySelector(".woodland-world");
    const layer = id && world && [...world.children].find(node => node.dataset.layer === id);
    const projection = sceneViewport(viewport.clientWidth, viewport.clientHeight);
    const anchor = actorIndex.get(id)?.anchor;
    if (!layer || !projection || !anchor) {
      targetRing?.remove();
      targetRing = null;
      return;
    }
    if (!targetRing) {
      const ns = "http://www.w3.org/2000/svg";
      targetRing = document.createElementNS(ns, "svg");
      targetRing.classList.add("woodland-target-ring");
      targetRing.setAttribute("viewBox", "0 0 156 40");
      targetRing.setAttribute("aria-hidden", "true");
      const line = document.createElementNS(ns, "polyline");
      const points = Array.from({length: 33}, (_, i) => {
        const angle = i * 2 * Math.PI / 32;
        return `${78 + 78 * Math.cos(angle)},${20 + 20 * Math.sin(angle)}`;
      });
      line.setAttribute("points", points.join(" "));
      line.setAttribute("fill", "none");
      line.setAttribute("stroke", "#e8c173");
      line.setAttribute("stroke-width", "3");
      targetRing.append(line);
    }
    const {left, top, scale} = projection;
    const rect = ring
      ? [(ring.rect[0] - left) / scale, (ring.rect[1] - top) / scale,
        ring.rect[2] / scale, ring.rect[3] / scale]
      : [anchor[0] - 78, anchor[1] - 15, 156, 40];
    const [x, y, w, h] = rect;
    Object.assign(targetRing.style, {
      left: `${x}px`, top: `${y}px`,
      width: `${w}px`, height: `${h}px`, zIndex: layer.style.zIndex,
    });
    // Match the scene's actor depth: the ring is painted immediately behind it.
    if (targetRing.nextSibling !== layer) world.insertBefore(targetRing, layer);
    targetRing.dataset.actor = id;
  }

  function focusLegacyTarget(id) {
    if (stage !== "targeting") return;
    legacyTarget = id;
    renderTargetRing();
  }

  function renderMarkers() {
    markers.replaceChildren();
    renderTargetRing();
    if (portable) return;
    if (stage !== "targeting") return;
    const choices = contextTargets();
    const ordered = [...actors].sort((a, b) => a.anchor[1] - b.anchor[1]);
    for (const [depth, {instance_id:id, anchor:[x,y]}] of ordered.entries()) {
      const candidate = choices.find(value => value.id === id);
      if (!candidate) continue;
      const body = el("div", "woodland-target-body");
      body.dataset.actor = id;
      Object.assign(body.style, {left: `${(x - 90) / 19.2}%`, top: `${(y - 200) / 10.8}%`,
        width: `${180 / 19.2}%`, height: `${220 / 10.8}%`, zIndex: depth + 1});
      if (candidate.enabled) {
        body.addEventListener("pointerenter", () => focusLegacyTarget(id));
        body.addEventListener("pointerdown", () => focusLegacyTarget(id));
        body.addEventListener("click", () => chooseTarget(id));
      }
      markers.append(body);
    }
  }

  function details(label,id) {
    const section = el("section","woodland-detail");
    if (id) {
      section.append(el("h4","",label+" · "+name(id)));
      appendResources(section,id);
    }
    return section;
  }

  function labelOffer(offer) {
    const {intent} = offer;
    if (intent.action==="move")return intent.move_key;
    if (intent.action==="escape")return "Smoke Bomb";
    if (intent.action==="potion")return itemNames[intent.item_id]??pretty(intent.item_id);
    return pretty(intent.inventory_action_id ?? intent.action);
  }

  function focusControl(control) {
    if (!control) return;
    control.focus({preventScroll: true});
    // Reveal the focused item by moving only the overlay's scroll position.
    if (!commandContent.contains(control)) return;
    const scroller = control.closest(".woodland-ability-grid") ?? commandContent;
    const panel = scroller.getBoundingClientRect();
    const item = control.getBoundingClientRect();
    const inset = 4;
    if (item.top < panel.top + inset) {
      scroller.scrollTop += item.top - panel.top - inset;
    } else if (item.bottom > panel.bottom - inset) {
      scroller.scrollTop += item.bottom - panel.bottom + inset;
    }
  }

  function render(focusKey) {
    if (!isCurrent()) return;
    if (portable && stage !== "error") {
      host.dataset.stage = stage;
      try {
        portable.mount(field, {
          battle: current, playback: stage === "execution" || stage === "loading",
          can_skip: Boolean(playback),
          recovery: stage === "recovery",
          feedback: stage === "loading" ? "Preparing the battlefield" : "",
        });
        if (portable.healthy) onPortableReady?.();
        renderMarkers();
        announcements.textContent = feedback.textContent;
        return;
      } catch (error) {
        onPortableError?.(error);
        fallbackPortable();
        return;
      }
    }
    renderStatus();
    renderMarkers();
    host.dataset.stage=stage;
    options.disabled = busy || !["commands","targeting","abilities"].includes(stage);
    controls.replaceChildren();
    commandContent.replaceChildren();
    commandContent.scrollTop = 0;
    if (stage === "execution") {
      if (!feedback.textContent) {
        feedback.textContent = "Resolving action…";
        announcements.textContent = feedback.textContent;
      }
      controls.append(commandPanel);
      if (playback) {
        const skip = button("Skip playback","skip",()=>playback?.abort());
        commandContent.append(skip);
        focusControl(skip);
      }
      return;
    }
    const title = {loading:catalog.scenes[sceneId].label,commands:activeName()||"Commands",targeting:"Choose a target",abilities:context==="items"?"Items":"Choose an ability",recovery:"Result awaiting save",error:"Woodland Road unavailable"}[stage];
    const heading=el("div","woodland-control-heading");
    heading.append(el("h2","",title));
    controls.append(heading);
    if (["commands","recovery","error"].includes(stage)) {
      heading.append(button("Classic view","classic",()=>onClassic(currentView)));
    }
    const choices=el("div",stage==="commands" ? "woodland-command-row" : "woodland-choices");
    commandContent.append(choices);
    controls.append(commandPanel);
    if (stage==="loading") choices.append(el("p","","Preparing the battlefield…"));
    if (stage==="commands") {
      for (const [label,kind] of commands) {
        const offers=contextOffers(kind);
        const available=kind==="items" || offers.some(offer=>offer.enabled) ||
          (kind==="move" && moveOffers(current,true).some(offer=>offer.enabled));
        choices.append(button(label,kind,()=>enter(kind),available,available ? null : offers[0]?.disabled_reason));
      }
    }
    if (stage==="targeting") {
      for (const option of contextTargets()) {
        const target = button(name(option.id),option.id,()=>chooseTarget(option.id),option.enabled,
          option.enabled ? null : targetReason(option.id));
        target.dataset.actor=option.id;
        if (option.enabled) {
          target.addEventListener("focus", () => focusLegacyTarget(option.id));
          target.addEventListener("pointerenter", () => focusLegacyTarget(option.id));
        }
        choices.append(target);
      }
      if(context==="items"&&contextOffers().some(({intent})=>intent.target_instance_id==null)) {
        choices.append(button("Other items","other-items",()=>{stage="abilities";selected=null;render();}));
      }
    }
    if (stage==="targeting"||stage==="abilities") {
      heading.append(button("Back","back",goBack));
    }
    if (stage==="abilities") {
      const grid=el("div","woodland-ability-grid");
      const offered=contextOffers();
      const emptyPack=context==="items" && !offered.some(offer=>offer.enabled);
      const offers=emptyPack ? [] : offered.filter(({intent})=>intent.target_instance_id===selected);
      for (const [index,offer] of offers.entries()) {
        grid.append(button(labelOffer(offer),"offer-"+index,()=>void execute(offer),offer.enabled,offer.disabled_reason));
      }
      if (!offers.length) grid.append(el("p","",context==="items"
        ? "No items are currently available." : "No offered abilities."));
      const side = el("div","woodland-ability-side");
      if (context === "move") {
        const superOffers = moveOffers(current, true).filter(offer =>
          selected === null || offer.intent.target_instance_id === selected);
        const available = superOffers.some(offer => offer.enabled);
        const activation = el("div","woodland-super-control");
        appendResources(activation,current.actor_instance_id,{onlySuper:true});
        activation.append(button(superMode?"Return to abilities":"Activate Super","super",()=>{
          superMode=!superMode;
          if(!contextOffers().some(offer=>offer.intent.target_instance_id===selected)) {
            selected=null;stage="targeting";
          }
          render();
        }, available || superMode, superOffers[0]?.disabled_reason ?? "super_unavailable"));
        side.append(activation);
      }
      choices.append(grid);
      if (!emptyPack) {
        choices.classList.add("woodland-ability-layout");
        const facts = el("div","woodland-ability-details");
        facts.append(details("Active",current.actor_instance_id),details("Target",selected));
        if (!side.childElementCount) side.style.gridTemplateRows = "minmax(0,1fr)";
        side.append(facts);
        choices.append(side);
      }
    }
    if (stage==="recovery") choices.append(button("Retry saving result","recover",()=>void recover()));
    if (stage==="error") choices.append(el("p","",notice));
    renderNotice(notice);
    if (stage!=="loading") {
      const focus=Array.from(controls.querySelectorAll("button:not(:disabled)"));
      focusControl(focus.find(node=>node.dataset.choice===focusKey) ??
        focus.find(node=>!node.hasAttribute("data-unavailable-action") &&
          !["classic","super","back","options"].includes(node.dataset.choice)) ??
        focus[0]);
    }
  }

  function renderNotice(message) {
    announcements.textContent=message;
    let label=commandContent.querySelector(".woodland-notice");
    if(!label){label=el("p","woodland-notice");commandContent.append(label);}
    label.textContent=message;
    label.hidden=!message||stage==="error";
  }

  function showEvent(event) {
    const message=resultText(event);
    const affected=name(event.target_instance_id ?? event.actor_instance_id);
    const details=[...event.resource_changes.map(change=>`${change.amount>0?"+":""}${change.amount} ${({health:"HP",mana:"MP",super:"Super"})[change.resource_type]??change.resource_type}`),
      ...event.statuses_applied.map(pretty),...event.outcomes.map(outcome=>pretty(outcome.outcome_type))];
    feedback.textContent=[affected,message,...details].filter(Boolean).join(" · ");
    feedback.dataset.eventId=event.event_id;
    sceneFeedback.show(event);
    announcements.textContent=feedback.textContent;
    host.dispatchEvent(new CustomEvent("woodland-result",{detail:{
      eventId:event.event_id,contentId:event.action_content_id,sequence:event.sequence,
    }}));
    if (portable) render();
  }

  async function reconcile(nextView, message, rejectedStage) {
    if (!isCurrent()) return;
    currentView=nextView;
    onView(nextView);
    notice=message;
    const next = await runtime.combatEligibility();
    if (!isCurrent()) return;
    if (!next || next.battle_id!==battleId || !nextView.interaction_phase) {onExit(nextView);return;}
    const sameOpportunity = rejectedStage && !nextView.settlement_pending &&
      next.revision === current.revision && next.actor_instance_id === current.actor_instance_id;
    current=next;
    if (sameOpportunity) stage=rejectedStage;
    else {
      selected=null;context=null;superMode=false;
      stage=nextView.settlement_pending?"recovery":"commands";
    }
    if (stage !== "recovery" && !next.action_opportunity) {
      onClassic(nextView);
      return;
    }
    await scene.reconcile(next.combatants);
    if (!isCurrent()) return;
    feedback.textContent="";
    busy=false;
    render();
  }

  async function recover() {
    if(busy)return;
    busy=true;stage="execution";render();
    try {await reconcile(await runtime.recoverBattleSettlement(),"");}
    catch {await recoverView("Could not confirm the save. Check the current battle before trying again.");}
  }

  async function recoverView(message) {
    if(!isCurrent())return;
    try {await reconcile(await runtime.currentView(),message);}
    catch {
      if(!isCurrent())return;
      busy=false;stage="error";
      notice="The result could not be confirmed and the current state could not be refreshed. Switch to Classic or reload when connected.";
      // The portable surface does not own the error screen. Restore the
      // legacy controls before rendering its Classic escape.
      if (portable) fallbackPortable();
      else render();
    }
  }

  async function playBatch(batch) {
    const events = orderedBatch(batch, battleId);
    if (!events.length || seenBatches.has(batch.batch_id) || !isCurrent()) return;
    seenBatches.add(batch.batch_id);
    sceneFeedback.clear();
    playback = new AbortController();
    const {signal} = playback;
    stage = "execution";
    render();
    try {
      await scene.prepareBatch?.(events);
      for (const event of events) {
        if (signal.aborted || !isCurrent()) break;
        await scene.play(event, () => showEvent(event), signal, reduced.matches);
      }
    } finally {
      scene.cancelBatch?.();
      if (signal.aborted || !isCurrent()) sceneFeedback.clear();
      playback = null;
    }
  }

  async function finishIntent(result, previousStage) {
    try {
      if (result.accepted) await playBatch(result.result_batch);
      await reconcile(result.view, "", result.accepted ? null : previousStage);
      if (!result.accepted && isCurrent()) showUnavailable(result.rejection_reason);
    } catch {
      await recoverView("The result could not be confirmed. The current state was refreshed without retrying your action.");
    }
  }

  async function execute(offer) {
    if (!offer.enabled||busy||!isCurrent()) return;
    const previousStage = stage;
    busy=true;stage="execution";notice="";render();
    try {
      const result=await runtime.submitBattleIntent({...offer.intent,kind:"battle_intent"});
      if(!isCurrent())return;
      // Release the UI command acknowledgment before playback so Skip remains
      // usable. The battle stays busy until its authoritative result is reconciled.
      if (result.accepted) void finishIntent(result, previousStage);
      else await finishIntent(result, previousStage);
      return {accepted: result.accepted};
    } catch {
      await recoverView("The result could not be confirmed. The current state was refreshed without retrying your action.");
      return {accepted: false};
    }
  }

  function directional(delta) {
    const buttons=Array.from(controls.querySelectorAll("button:not(:disabled)"));
    if(!buttons.length)return;
    const at=buttons.indexOf(document.activeElement);
    focusControl(buttons[(Math.max(0,at)+delta+buttons.length)%buttons.length]);
  }
  host.addEventListener("keydown",event=>{
    if (portable) return;
    if(event.key==="Escape"&&["targeting","abilities"].includes(stage)){event.preventDefault();goBack();}
    const keyDelta={ArrowLeft:-1,ArrowUp:-1,ArrowRight:1,ArrowDown:1}[event.key];
    if(keyDelta){event.preventDefault();directional(keyDelta);}
  },{signal:life.signal});
  host.addEventListener("focusin",event=>{
    const id=event.target.dataset.actor;
    for(const marker of markers.children)marker.classList.toggle("woodland-marked",marker.dataset.actor===id);
  },{signal:life.signal});
  function gamepad() {
    const pad=Array.from(navigator.getGamepads?.()??[]).find(value=>value?.mapping==="standard");
    const buttons=pad?.buttons??[];
    const press=(i)=>buttons[i]?.pressed&&!lastButtons[i];
    const focused = document.activeElement;
    if (focused?.closest("#unavailable-dialog[open]")) {
      if (press(0) || press(1)) focused.click();
    } else if (focused && host.contains(focused)) {
      if(press(12)||press(14))directional(-1);
      if(press(13)||press(15))directional(1);
      if(press(0)&&document.activeElement instanceof HTMLButtonElement) document.activeElement.click();
      if(press(1)&&["targeting","abilities"].includes(stage))goBack();
    }
    lastButtons=buttons.map(value=>value.pressed);
    gamepadFrame=requestAnimationFrame(gamepad);
  }

  render();
  if (!portable && gamepadFrame == null) gamepadFrame=requestAnimationFrame(gamepad);
  void scene.start().then(async () => {
    if (!isCurrent()) return;
    onReady();
    // Attachment only plays the opening batch. Later batches arrive with submitted intents.
    if (openingBatch?.action_revision === 0) await playBatch(openingBatch);
    if (!isCurrent()) return;
    feedback.textContent = "";
    stage = currentView.settlement_pending ? "recovery" : "commands";
    render();
  }).catch(()=>{
    if(!isCurrent())return;
    scene.dispose();
    onReady();
    stage="error";notice="Battlefield artwork could not load. You can continue in the classic view.";
    render();
  });

  return {dispose(){
    life.abort();
    playback?.abort();
    cancelAnimationFrame(gamepadFrame);
    portable?.dispose();
    sceneFeedback.dispose();
    scene.dispose();
    host.replaceChildren();
    host.hidden=true;
  }};
}
