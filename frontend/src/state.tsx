import {createContext,useContext,useMemo,useState,type PropsWithChildren} from 'react';
type Privacy={privateMode:boolean;toggle:()=>void};const PrivacyContext=createContext<Privacy|null>(null);
type AccountSelection={accountId:string;setAccountId:(id:string)=>void};const AccountContext=createContext<AccountSelection|null>(null);
export function AppStateProvider({children}:PropsWithChildren){const [privateMode,setPrivate]=useState(()=>localStorage.getItem('privacy')==='true');const [accountId,setAccount]=useState(()=>localStorage.getItem('selected-account')??'');const privacy=useMemo(()=>({privateMode,toggle:()=>setPrivate(value=>{localStorage.setItem('privacy',String(!value));return !value})}),[privateMode]);const account=useMemo(()=>({accountId,setAccountId:(id:string)=>{localStorage.setItem('selected-account',id);setAccount(id)}}),[accountId]);return <PrivacyContext.Provider value={privacy}><AccountContext.Provider value={account}>{children}</AccountContext.Provider></PrivacyContext.Provider>}
export const PrivacyProvider=AppStateProvider;
export function usePrivacy(){const value=useContext(PrivacyContext);if(!value)throw new Error('AppStateProvider missing');return value}
export function useAccountSelection(){const value=useContext(AccountContext);if(!value)throw new Error('AppStateProvider missing');return value}
