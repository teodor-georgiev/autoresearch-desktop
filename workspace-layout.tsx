import React,{useEffect,useRef,useState} from 'react';
export type WorkspaceLayout={left:number;right:number;navOpen:boolean;contextOpen:boolean};
export const defaultLayout:WorkspaceLayout={left:220,right:260,navOpen:true,contextOpen:true};
export function useWindowWidth(){const [width,setWidth]=useState(window.innerWidth);useEffect(()=>{const update=()=>setWidth(window.innerWidth);window.addEventListener('resize',update);return()=>window.removeEventListener('resize',update)},[]);return width}
export function effectiveLayout(layout:WorkspaceLayout,width:number,focused:boolean){
 const nav=layout.navOpen&&!focused,context=layout.contextOpen&&!focused;
 const drawer=width<851;
 let left=nav?layout.left:0,right=context&&!drawer?layout.right:0;
 const space=Math.max(0,width-460-(nav?6:0)-(right?6:0));
 const excess=Math.max(0,left+right-space);
 if(excess){const lroom=Math.max(0,left-176),rroom=Math.max(0,right-200),room=lroom+rroom;const cut=Math.min(excess,room);if(room){left-=Math.round(cut*lroom/room);right-=Math.round(cut*rroom/room)}}
 return {left,right,nav,context,drawer,maxLeft:Math.max(176,Math.min(360,width-460-(right?right+6:0)-6)),maxRight:Math.max(200,Math.min(480,width-460-(left?left+6:0)-6))};
}
export function ResizeHandle({side,value,max,onPreview,onCommit}:{side:'left'|'right';value:number;max:number;onPreview:(n:number)=>void;onCommit:(n:number)=>void}){
 const min=side==='left'?176:200;
 const drag=useRef<{x:number;start:number;latest:number}|null>(null);
 const clamp=(n:number)=>Math.max(min,Math.min(max,Math.round(n)));
 const change=(e:React.PointerEvent)=>{if(!drag.current)return;const next=clamp(drag.current.start+(e.clientX-drag.current.x)*(side==='left'?1:-1));drag.current.latest=next;onPreview(next)};
 const finish=()=>{if(drag.current){const n=drag.current.latest;drag.current=null;onCommit(n)}};
 return <div className={'pane-resizer '+side} role="separator" aria-label={side==='left'?'Resize project navigation':'Resize project context'} aria-orientation="vertical" aria-valuemin={min} aria-valuemax={max} aria-valuenow={value} tabIndex={0} title="Drag to resize; arrow keys adjust; double-click resets width"
 onPointerDown={e=>{if(e.button!==0)return;e.preventDefault();e.currentTarget.focus();e.currentTarget.setPointerCapture(e.pointerId);drag.current={x:e.clientX,start:value,latest:value}}}
 onPointerMove={change} onPointerUp={finish} onPointerCancel={finish} onLostPointerCapture={finish}
 onDoubleClick={()=>onCommit(clamp(side==='left'?220:260))}
 onKeyDown={e=>{let n:number|undefined;if(e.key==='ArrowLeft')n=value+(side==='left'?-16:16);else if(e.key==='ArrowRight')n=value+(side==='left'?16:-16);else if(e.key==='Home')n=min;else if(e.key==='End')n=max;if(n!==undefined){e.preventDefault();onCommit(clamp(n))}}}/>;
}
