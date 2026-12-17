import {useEffect, useRef, useState} from 'react';
import {NavLink, Outlet, useNavigate} from 'react-router-dom';
import {api,type Account} from '../api/client';
import {useAccountSelection,usePrivacy} from '../state';

const links = [
  ['/', 'Dashboard'],
  ['/import', 'Import'],
  ['/transactions', 'Transactions'],
  ['/review', 'Review'],
  ['/categories', 'Categories'],
  ['/recurring', 'Recurring'],
  ['/insights', 'Insights'],
  ['/reports', 'Reports'],
  ['/settings', 'Settings'],
] as const;

const shortcuts = [
  ['g then d', 'Dashboard'],
  ['g then t', 'Transactions'],
  ['g then r', 'Review queue'],
  ['g then i', 'Import statement'],
  ['/', 'Focus transaction search'],
  ['p', 'Toggle privacy mode'],
  ['?', 'Show keyboard shortcuts'],
] as const;

export function Shell() {
  const navigate = useNavigate();
  const privacy = usePrivacy();
  const accountSelection = useAccountSelection();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [reviewCount, setReviewCount] = useState(0);
  const [showShortcuts, setShowShortcuts] = useState(false);
  const pendingKey = useRef<string | null>(null);

  useEffect(() => {
    api<Account[]>('/accounts').then(setAccounts).catch(() => undefined);
    api<{count: number}>('/review/count').then((result) => setReviewCount(result.count)).catch(() => undefined);
  }, []);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      const isTyping = target?.matches('input, textarea, select, [contenteditable="true"]');
      if (event.key === 'Escape' && showShortcuts) {
        setShowShortcuts(false);
        return;
      }
      if (isTyping) return;
      if (pendingKey.current === 'g') {
        const destinations: Record<string, string> = {d: '/', t: '/transactions', r: '/review', i: '/import'};
        const destination = destinations[event.key.toLowerCase()];
        pendingKey.current = null;
        if (destination) {
          event.preventDefault();
          navigate(destination);
        }
        return;
      }
      if (event.key.toLowerCase() === 'g') {
        pendingKey.current = 'g';
        window.setTimeout(() => { pendingKey.current = null; }, 1000);
      } else if (event.key.toLowerCase() === 'p') {
        event.preventDefault();
        privacy.toggle();
      } else if (event.key === '?') {
        event.preventDefault();
        setShowShortcuts(true);
      } else if (event.key === '/') {
        event.preventDefault();
        navigate('/transactions');
        window.setTimeout(() => document.querySelector<HTMLInputElement>('[data-global-search]')?.focus(), 50);
      }
    }
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [navigate, privacy, showShortcuts]);

  return <div className="app">
    <a className="skip" href="#main">Skip to content</a>
    <aside>
      <div className="brand"><span>SA</span><strong>Statement<br/>Analyser</strong></div>
      <nav aria-label="Main navigation">
        {links.map(([to, label]) => <NavLink key={to} to={to} end={to === '/'}>
          {label}{label === 'Review' && reviewCount > 0 && <span className="nav-count" aria-label={`${reviewCount} to review`}>{reviewCount}</span>}
        </NavLink>)}
      </nav>
      <p className="local-note">● Local & private</p>
      <button className="shortcut-button" onClick={() => setShowShortcuts(true)}>? Shortcuts</button>
    </aside>
    <header>
      <label className="account-switch"><span className="eyebrow">ACCOUNT</span><select aria-label="Current account" value={accountSelection.accountId} onChange={event=>accountSelection.setAccountId(event.target.value)}><option value="">All accounts</option>{accounts.map(account=><option key={account.id} value={account.id}>{account.name}</option>)}</select></label>
      <div className="top-actions">
        <button className="quiet" onClick={privacy.toggle} aria-pressed={privacy.privateMode}>{privacy.privateMode ? 'Show amounts' : 'Hide amounts'}</button>
        <button className="avatar" onClick={async () => { await api('/auth/logout', {method: 'POST'}); navigate('/login'); }} aria-label="Log out">TN</button>
      </div>
    </header>
    <main id="main"><Outlet/></main>
    <nav className="mobile-nav" aria-label="Mobile navigation">
      {links.slice(0, 4).map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}
    </nav>
    {showShortcuts && <div className="dialog-backdrop" onMouseDown={() => setShowShortcuts(false)}>
      <section className="dialog shortcuts-dialog" role="dialog" aria-modal="true" aria-labelledby="shortcuts-title" onMouseDown={(event) => event.stopPropagation()}>
        <div className="card-title"><h2 id="shortcuts-title">Keyboard shortcuts</h2><button aria-label="Close shortcuts" onClick={() => setShowShortcuts(false)}>×</button></div>
        <dl>{shortcuts.map(([keys, action]) => <div key={keys}><dt>{keys}</dt><dd>{action}</dd></div>)}</dl>
      </section>
    </div>}
  </div>;
}
