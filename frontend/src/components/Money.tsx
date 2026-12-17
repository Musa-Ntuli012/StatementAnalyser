import {usePrivacy} from '../state';
const formatter=new Intl.NumberFormat('en-ZA',{style:'currency',currency:'ZAR'});
export function Money({cents}:Readonly<{cents:number}>){const {privateMode}=usePrivacy();if(privateMode)return <span className="money">R ••••</span>;const outgoing=cents<0;return <span className={`money ${outgoing?'out':'in'}`} aria-label={`${formatter.format(Math.abs(cents)/100)} ${outgoing?'out':'in'}`}>{outgoing?'↓ ': '↑ '}{outgoing?`(${formatter.format(Math.abs(cents)/100)})`:formatter.format(cents/100)}</span>}
