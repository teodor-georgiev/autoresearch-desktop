import React from 'react';
const paths:Record<string,React.ReactNode>={
 logo:<><path d="M12 2.5 21 7.7v8.6L12 21.5 3 16.3V7.7Z"/><path d="m3 7.7 9 5.2 9-5.2M12 13v8.5M7.5 5.1l9 5.2"/><circle cx="12" cy="12.9" r="1.2" fill="currentColor" stroke="none"/></>,
 chat:<path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H5l1.8-4A7.5 7.5 0 1 1 20 11.5Z"/>,
 experiments:<><path d="M9 3h6M10 3v6l-6 10a1.4 1.4 0 0 0 1.2 2h13.6a1.4 1.4 0 0 0 1.2-2L14 9V3M7 15h10"/><path d="M10 18h.01M14 12h.01"/></>,
 tasks:<><rect x="4" y="4" width="16" height="17" rx="2"/><path d="M9 4V2h6v2M8 11l1 1 2-2M13 11h4M8 16l1 1 2-2M13 16h4"/></>,
 paper:<><path d="M6 3h8l5 5v13H6zM14 3v5h5M9 12h7M9 16h7"/></>,
 library:<><path d="M4 5h4v15H4zM10 5h4v15h-4zM16 5l3-1 4 14-3 1z"/></>,
 providers:<><path d="M9 3v5m6-5v5M7 8h10v4a5 5 0 0 1-10 0ZM12 17v4"/></>,
 folder:<path d="M3 7V5a1 1 0 0 1 1-1h5l2 3h9a1 1 0 0 1 1 1v11H3Z"/>,
 plus:<path d="M12 5v14M5 12h14"/>,
 search:<><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 4 4"/></>,
 panel:<><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/></>,
 save:<><path d="M5 3h12l4 4v14H3V3zM7 3v7h10V3M7 21v-7h10v7"/></>,
 send:<><path d="m12 19 0-14M5 12l7-7 7 7"/></>,
 download:<><path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/></>,
 formula:<path d="M18 4H6l8 8-8 8h12"/>,
 chart:<><path d="M3 3v18h18M7 16l5-6 4 3 5-7"/></>,
 file:<path d="M5 3h9l5 5v13H5zM14 3v5h5"/>,
 clip:<path d="m8 13 6-6a3 3 0 0 1 4 4l-8 8a5 5 0 0 1-7-7l9-9"/>,
 eye:<><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></>,
 copy:<><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/></>,
 clock:<><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
 activity:<path d="M2 12h5l3-7 4 14 3-7h5"/>,
 agents:<><circle cx="9" cy="8" r="3"/><path d="M3 20v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6M18 14a5 5 0 0 1 3 5"/></>,
 database:<><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/></>,
 memory:<><rect x="4" y="5" width="16" height="14" rx="2"/><path d="M8 9h8M8 13h8M8 17h4"/></>,
 chevron:<path d="m7 10 5 5 5-5"/>,
 shield:<path d="m12 3 8 3v7c0 4-5 7-8 9-3-2-8-5-8-9V6zM8 12l3 3 5-6"/>,
};
export function Icon({name,size=18,className=''}:{name:string;size?:number;className?:string}){
 return <svg className={'ui-icon '+className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{paths[name]||paths.file}</svg>;
}
