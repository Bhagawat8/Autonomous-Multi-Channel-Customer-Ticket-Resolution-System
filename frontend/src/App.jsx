import React, { useState, useEffect, useRef } from 'react';
import { 
  Play, Sparkles, Database, FileText, Activity, AlertCircle, CheckCircle2, 
  HelpCircle, ChevronRight, Terminal, User, Mail, DollarSign, ShieldAlert,
  Loader2, RefreshCw, Layers, ArrowRight, FileCheck, Landmark
} from 'lucide-react';

const API_BASE = ''; // Same-domain fetch

export default function App() {
  const [tickets, setTickets] = useState([]);
  const [activeTicket, setActiveTicket] = useState(null);
  const [selectedTicketId, setSelectedTicketId] = useState('');
  
  // Custom ticket compose fields
  const [customEmail, setCustomEmail] = useState('john.doe@email.com');
  const [customSubject, setCustomSubject] = useState('Need standard refund for order ORD-1004');
  const [customBody, setCustomBody] = useState('Hello, I received my running shoes but they are size 9 instead of size 10. Can I get a full refund please? ORD-1004 is my order.');
  
  const [isRunning, setIsRunning] = useState(false);
  const [activeTab, setActiveTab] = useState('dashboard'); // 'dashboard', 'database', 'audits', 'kb'
  const [dbTab, setDbTab] = useState('orders'); // 'orders', 'customers', 'products', 'replies'
  
  // App-wide data store states (reactive!)
  const [storeData, setStoreData] = useState({
    customers: [],
    orders: [],
    products: [],
    replies: [],
    escalations: [],
    refunds: []
  });
  
  const [auditHistory, setAuditHistory] = useState([]);
  const [activeAudit, setActiveAudit] = useState(null);
  const [consoleLogs, setConsoleLogs] = useState([]);
  const consoleEndRef = useRef(null);

  // Load initial dataset
  useEffect(() => {
    fetchTickets();
    fetchStoreData();
    fetchAudits();
  }, []);

  useEffect(() => {
    if (consoleEndRef.current) {
      consoleEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [consoleLogs]);

  const fetchTickets = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/tickets`);
      const data = await res.json();
      setTickets(data);
      if (data.length > 0) {
        handleSelectTicket(data[0]);
      }
    } catch (e) {
      console.error("Failed to load tickets", e);
    }
  };

  const fetchStoreData = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/data`);
      const data = await res.json();
      setStoreData(data);
    } catch (e) {
      console.error("Failed to load data store", e);
    }
  };

  const fetchAudits = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/audits`);
      const data = await res.json();
      setAuditHistory(data);
    } catch (e) {
      console.error("Failed to load audits", e);
    }
  };

  const handleSelectTicket = (t) => {
    setActiveTicket(t);
    setSelectedTicketId(t.ticket_id);
    setActiveAudit(null);
    setConsoleLogs([
      { type: 'info', text: `📁 Loaded Ticket ${t.ticket_id} context.` },
      { type: 'info', text: `✉️ Customer: ${t.customer_email}` },
      { type: 'info', text: `🔹 Subject: "${t.subject}"` },
      { type: 'info', text: `👉 Click "Run Autonomous Agent" below to process.` }
    ]);
  };

  const handleSelectCustom = () => {
    setSelectedTicketId('CUSTOM');
    setActiveTicket({
      ticket_id: `TKT-${Math.floor(100 + Math.random() * 900)}`,
      customer_email: customEmail,
      subject: customSubject,
      body: customBody,
      source: 'email',
      created_at: new Date().toISOString(),
      tier: 1
    });
    setActiveAudit(null);
    setConsoleLogs([
      { type: 'info', text: `✏️ Composed Custom Mock Ticket.` },
      { type: 'info', text: `👉 Click "Run Autonomous Agent" to process.` }
    ]);
  };

  // Run the ticket through the agent and simulate a live terminal feed
  const handleRunAgent = async () => {
    if (!activeTicket || isRunning) return;
    setIsRunning(true);
    setConsoleLogs([]);
    setActiveAudit(null);

    // Initial Logs
    addLog('system', '🚀 Initializing Apex Autonomous Support Agent (v0.1.0)...');
    await sleep(400);
    addLog('triage', `🔍 Triaging Ticket ${activeTicket.ticket_id}: analyzing email body...`);
    await sleep(600);

    try {
      const res = await fetch(`${API_BASE}/api/run-ticket`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ticket_id: activeTicket.ticket_id,
          customer_email: activeTicket.customer_email,
          subject: activeTicket.subject,
          body: activeTicket.body,
          source: activeTicket.source,
          created_at: activeTicket.created_at,
          tier: Number(activeTicket.tier || 1)
        })
      });

      const auditRec = await res.json();
      
      // Simulate real-time console streaming from the backend's recorded tool events
      const triageInfo = auditRec.triage || {};
      const signals = triageInfo.signals || {};
      
      addLog('triage', `📊 Inferred Signals: [Damage: ${signals.mentions_damage}, Refund: ${signals.mentions_tier_or_instant_refund}, Defect: ${signals.mentions_defect}]`);
      await sleep(500);
      addLog('system', `🤖 Starting LangGraph ReAct Loop (Model: ${auditRec.model || 'gpt-5-nano'})...`);
      await sleep(600);

      const events = auditRec.tool_events || [];
      if (events.length === 0) {
        addLog('warning', `⚠️ No intermediate API calls needed. Applying fallback policies.`);
      }

      for (let i = 0; i < events.length; i++) {
        const ev = events[i];
        addLog('tool', `🛠️ Invoking Tool [${ev.tool}] with arguments: ${JSON.stringify(ev.args)}`);
        await sleep(700);

        if (ev.retries_used > 0) {
          addLog('warning', `⚠️ transient connection timeout. ChaosTransport retrying... (attempt ${ev.retries_used}/${ev.retries_used + 1})`);
          await sleep(600);
        }

        const isErr = ev.result && (ev.result.error || ev.result.ok === false);
        if (isErr) {
          addLog('error', `❌ Tool [${ev.tool}] returned Error: ${JSON.stringify(ev.result)}`);
        } else {
          addLog('success', `✅ Tool [${ev.tool}] success. Hash: ${ev.result_sha256_16}`);
        }
        await sleep(500);
      }

      if (auditRec.error) {
        addLog('error', `🚨 API error encountered: ${auditRec.error}`);
        await sleep(400);
        addLog('warning', `⚡ 3-Layer Recovery Triggered: Attempting repair user message loop...`);
        await sleep(600);
        addLog('warning', `⚡ Forced Specialist Escalation & Reply issued.`);
      }

      const outcome = auditRec.outcome || 'resolved';
      if (outcome === 'resolved') {
        addLog('success', `🎉 Ticket successfully RESOLVED autonomously! Customer response dispatched.`);
      } else {
        addLog('warning', `🔀 Ticket ESCALATED to human queue. Case reference: ${activeTicket.ticket_id}`);
      }

      // Set results and refresh databases
      setActiveAudit(auditRec);
      fetchStoreData();
      fetchAudits();

    } catch (e) {
      addLog('error', `🚨 Fatal backend web error processing ticket: ${e.message}`);
    } finally {
      setIsRunning(false);
    }
  };

  const addLog = (type, text) => {
    setConsoleLogs(prev => [...prev, { type, text, ts: new Date().toLocaleTimeString() }]);
  };

  const sleep = (ms) => new Promise(r => setTimeout(r, ms));

  return (
    <div className="flex flex-col h-screen bg-slate-950 text-slate-100 overflow-hidden">
      
      {/* Top Premium Navbar */}
      <header className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-slate-900/80 backdrop-blur-md sticky top-0 z-30">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-gradient-to-tr from-cyan-500 to-blue-600 rounded-lg shadow-lg shadow-cyan-500/20">
            <Sparkles className="h-5 w-5 text-white animate-pulse" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white flex items-center gap-2">
              Apex <span className="text-xs bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 px-2 py-0.5 rounded font-mono">Agent Suite</span>
            </h1>
            <p className="text-[10px] text-slate-400">Autonomous E-Commerce Client Triage Portal</p>
          </div>
        </div>

        {/* Tab Navigation */}
        <nav className="flex items-center gap-1 bg-slate-950/60 p-1 rounded-lg border border-slate-800">
          <button 
            onClick={() => setActiveTab('dashboard')}
            className={`flex items-center gap-2 px-4 py-1.5 rounded-md text-xs font-medium transition-all ${
              activeTab === 'dashboard' ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Activity className="h-3.5 w-3.5" />
            Live Console
          </button>
          <button 
            onClick={() => setActiveTab('database')}
            className={`flex items-center gap-2 px-4 py-1.5 rounded-md text-xs font-medium transition-all ${
              activeTab === 'database' ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Database className="h-3.5 w-3.5" />
            Mock Database
          </button>
          <button 
            onClick={() => setActiveTab('audits')}
            className={`flex items-center gap-2 px-4 py-1.5 rounded-md text-xs font-medium transition-all ${
              activeTab === 'audits' ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <FileCheck className="h-3.5 w-3.5" />
            Audits & Flags
          </button>
          <button 
            onClick={() => setActiveTab('kb')}
            className={`flex items-center gap-2 px-4 py-1.5 rounded-md text-xs font-medium transition-all ${
              activeTab === 'kb' ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <FileText className="h-3.5 w-3.5" />
            Rules & Policies
          </button>
        </nav>

        <div className="flex items-center gap-3">
          <button 
            onClick={() => { fetchStoreData(); fetchAudits(); }}
            className="p-1.5 text-slate-400 hover:text-slate-100 hover:bg-slate-800 rounded transition-all"
            title="Refresh database state"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
          <span className="text-[10px] text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded flex items-center gap-1.5 font-mono">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-ping"></span>
            SYS ONLINE
          </span>
        </div>
      </header>

      {/* Main Workspace Layout */}
      <main className="flex-1 flex overflow-hidden">
        
        {/* TAB 1: Live Dashboard */}
        {activeTab === 'dashboard' && (
          <div className="flex-1 flex overflow-hidden">
            
            {/* Sidebar: Tickets Queue */}
            <aside className="w-80 border-r border-slate-800 bg-slate-900/30 flex flex-col">
              <div className="p-4 border-b border-slate-800 bg-slate-900/60 flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-300 tracking-wider">TICKET QUEUE</span>
                <span className="text-[10px] bg-slate-800 text-slate-400 px-2 py-0.5 rounded font-mono font-bold">
                  {tickets.length} BLOCKED
                </span>
              </div>

              {/* Standard Tickets List */}
              <div className="flex-1 overflow-y-auto p-2 space-y-1">
                {tickets.map((t) => (
                  <button
                    key={t.ticket_id}
                    onClick={() => handleSelectTicket(t)}
                    className={`w-full text-left p-3 rounded-lg border transition-all ${
                      selectedTicketId === t.ticket_id
                        ? 'bg-cyan-500/10 border-cyan-500/40 shadow-md shadow-cyan-500/5'
                        : 'border-transparent bg-slate-900/10 hover:bg-slate-900/40 text-slate-300'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-[10px] font-mono font-bold text-cyan-400 bg-cyan-900/30 px-1.5 py-0.5 rounded border border-cyan-500/20">
                        {t.ticket_id}
                      </span>
                      <span className={`text-[9px] px-1.5 py-0.5 rounded font-mono ${
                        t.tier === 3 ? 'text-amber-400 bg-amber-500/10' : t.tier === 2 ? 'text-blue-400 bg-blue-500/10' : 'text-slate-400 bg-slate-500/10'
                      }`}>
                        {t.tier === 3 ? 'VIP' : t.tier === 2 ? 'PREMIUM' : 'STANDARD'}
                      </span>
                    </div>
                    <h3 className="text-xs font-medium text-slate-200 truncate">{t.subject}</h3>
                    <p className="text-[10px] text-slate-400 truncate mt-1">{t.body}</p>
                  </button>
                ))}

                {/* Custom Ticket Option */}
                <button
                  onClick={handleSelectCustom}
                  className={`w-full text-left p-3 rounded-lg border transition-all mt-4 ${
                    selectedTicketId === 'CUSTOM'
                      ? 'bg-purple-500/10 border-purple-500/40'
                      : 'border-dashed border-slate-800 bg-purple-950/5 hover:bg-purple-950/10 text-purple-400'
                  }`}
                >
                  <div className="flex items-center gap-1.5 text-[10px] font-mono font-bold text-purple-400">
                    <Sparkles className="h-3 w-3 animate-spin" />
                    COMPOSE CUSTOM TICKET
                  </div>
                  <p className="text-[10px] text-slate-400 mt-1">Provide custom email, order, or issue description.</p>
                </button>
              </div>
            </aside>

            {/* Middle Pane: Ticket Inspector & Logs Console */}
            <div className="flex-1 flex flex-col border-r border-slate-800 bg-slate-950/40">
              
              {/* Ticket Details Panel */}
              <div className="p-5 border-b border-slate-800 bg-slate-900/20">
                {selectedTicketId === 'CUSTOM' ? (
                  // Custom Ticket Editor fields
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2 text-xs font-mono font-semibold text-purple-400">
                        <Sparkles className="h-4 w-4" />
                        Interactive Custom Ticket Editor
                      </div>
                      <span className="text-[10px] text-slate-400 font-mono">Dynamic Mode</span>
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="text-[10px] text-slate-400 block mb-1">Customer Email</label>
                        <input 
                          type="text" 
                          value={customEmail}
                          onChange={(e) => { setCustomEmail(e.target.value); handleSelectCustom(); }}
                          className="w-full bg-slate-900 border border-slate-800 px-3 py-1 text-xs rounded text-slate-200 focus:outline-none focus:border-purple-500/40"
                        />
                      </div>
                      <div>
                        <label className="text-[10px] text-slate-400 block mb-1">Subject Title</label>
                        <input 
                          type="text" 
                          value={customSubject}
                          onChange={(e) => { setCustomSubject(e.target.value); handleSelectCustom(); }}
                          className="w-full bg-slate-900 border border-slate-800 px-3 py-1 text-xs rounded text-slate-200 focus:outline-none focus:border-purple-500/40"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="text-[10px] text-slate-400 block mb-1">Email Body Content</label>
                      <textarea 
                        rows={2}
                        value={customBody}
                        onChange={(e) => { setCustomBody(e.target.value); handleSelectCustom(); }}
                        className="w-full bg-slate-900 border border-slate-800 px-3 py-1.5 text-xs rounded text-slate-200 focus:outline-none focus:border-purple-500/40 resize-none"
                      />
                    </div>
                  </div>
                ) : activeTicket ? (
                  // Static Ticket Viewer
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className="text-[10px] font-mono font-bold text-cyan-400 bg-cyan-900/30 px-2 py-0.5 rounded border border-cyan-500/20">
                          {activeTicket.ticket_id}
                        </span>
                        <span className="text-[11px] font-mono text-slate-400 flex items-center gap-1.5">
                          <Mail className="h-3 w-3" />
                          {activeTicket.customer_email}
                        </span>
                      </div>
                      <span className="text-[10px] text-slate-500 font-mono">
                        Ingested: {new Date(activeTicket.created_at).toLocaleString()}
                      </span>
                    </div>
                    <h2 className="text-sm font-semibold text-slate-100">{activeTicket.subject}</h2>
                    <div className="bg-slate-900/80 p-3 rounded border border-slate-850 mt-3 text-xs text-slate-300 leading-relaxed font-mono whitespace-pre-wrap select-text">
                      {activeTicket.body}
                    </div>
                  </div>
                ) : (
                  <div className="text-center py-6 text-slate-500 text-xs">No ticket context loaded.</div>
                )}
              </div>

              {/* Console logs header */}
              <div className="px-5 py-3 border-b border-slate-800 bg-slate-900/30 flex items-center justify-between">
                <span className="text-xs font-mono font-semibold text-slate-400 flex items-center gap-2">
                  <Terminal className="h-4 w-4 text-cyan-400 animate-pulse" />
                  Apex Agent Real-Time Processing Console
                </span>
                <span className="text-[10px] text-slate-500 font-mono">Logs stream</span>
              </div>

              {/* Log Console Body */}
              <div className="flex-1 overflow-y-auto p-5 bg-slate-950 font-mono text-[11px] leading-relaxed space-y-2">
                {consoleLogs.map((log, idx) => {
                  let colorClass = 'text-slate-400';
                  if (log.type === 'system') colorClass = 'text-blue-400 font-bold';
                  if (log.type === 'triage') colorClass = 'text-cyan-400';
                  if (log.type === 'tool') colorClass = 'text-slate-300';
                  if (log.type === 'success') colorClass = 'text-emerald-400 font-bold';
                  if (log.type === 'warning') colorClass = 'text-amber-400 font-bold';
                  if (log.type === 'error') colorClass = 'text-rose-400 font-bold';
                  
                  return (
                    <div key={idx} className={`flex items-start gap-3 border-l-2 pl-3 ${
                      log.type === 'error' ? 'border-rose-500/40 bg-rose-500/5 py-1 pr-2 rounded' : 'border-slate-800'
                    }`}>
                      <span className="text-slate-600 select-none text-[10px]">{log.ts || '00:00:00'}</span>
                      <span className={colorClass}>{log.text}</span>
                    </div>
                  );
                })}
                {isRunning && (
                  <div className="flex items-center gap-2.5 text-cyan-400 font-bold pl-3 border-l-2 border-cyan-500/40 py-1 select-none animate-pulse">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>Agent executing Graph node ReAct loop...</span>
                  </div>
                )}
                <div ref={consoleEndRef} />
              </div>

              {/* Action bar */}
              <div className="p-4 border-t border-slate-800 bg-slate-900/60 flex items-center justify-between">
                <p className="text-[10px] text-slate-400 max-w-sm">
                  Click the action button to invoke the agent on the selected ticket. Mock tools include an active 14% failure rate.
                </p>
                <button
                  onClick={handleRunAgent}
                  disabled={!activeTicket || isRunning}
                  className="flex items-center gap-2 px-5 py-2 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 text-white font-semibold text-xs tracking-wide shadow-md shadow-cyan-500/20 hover:from-cyan-400 hover:to-blue-500 disabled:opacity-50 transition-all cursor-pointer"
                >
                  {isRunning ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      RUNNING AGENT...
                    </>
                  ) : (
                    <>
                      <Play className="h-4 w-4 fill-current" />
                      RUN AUTONOMOUS AGENT
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Right Pane: Live Decision Record & Draft Response */}
            <aside className="w-96 bg-slate-900/20 flex flex-col overflow-y-auto">
              <div className="p-4 border-b border-slate-800 bg-slate-900/60 flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-300 tracking-wider">RESOLUTION PREVIEW</span>
                <span className="text-[10px] text-slate-500 font-mono">Audit Decision</span>
              </div>

              {activeAudit ? (
                <div className="p-5 space-y-6">
                  
                  {/* Decision Tag Outcome */}
                  <div className="bg-slate-950/60 p-4 rounded-xl border border-slate-850 space-y-4">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] text-slate-400 font-mono">AGENT OUTCOME</span>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded tracking-wider ${
                        activeAudit.outcome === 'resolved' 
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' 
                          : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                      }`}>
                        {activeAudit.outcome.toUpperCase()}
                      </span>
                    </div>

                    <div className="flex items-center justify-between border-t border-slate-900 pt-3">
                      <span className="text-[10px] text-slate-400 font-mono">RULE CONFIDENCE</span>
                      <span className="text-xs font-mono font-bold text-cyan-400">
                        {Math.round(activeAudit.rule_based_confidence * 100)}%
                      </span>
                    </div>

                    <div className="flex items-center justify-between border-t border-slate-900 pt-3">
                      <span className="text-[10px] text-slate-400 font-mono">MIN TOOL CALLS</span>
                      <span className={`text-[10px] font-bold ${
                        activeAudit.min_tool_calls_satisfied ? 'text-emerald-400' : 'text-amber-400'
                      }`}>
                        {activeAudit.min_tool_calls_satisfied ? 'SATISFIED (3+)' : 'UNSATISFIED'}
                      </span>
                    </div>

                    {activeAudit.rule_flags && (
                      <div className="border-t border-slate-900 pt-3">
                        <span className="text-[10px] text-slate-400 font-mono block mb-1.5">POLICY FLAGS</span>
                        <div className="flex flex-wrap gap-1">
                          {activeAudit.rule_flags.map((fl, idx) => (
                            <span key={idx} className="text-[9px] bg-rose-500/10 text-rose-400 border border-rose-500/25 px-2 py-0.5 rounded font-mono">
                              {fl}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Customer Email Panel */}
                  <div className="space-y-2">
                    <span className="text-[10px] text-slate-400 font-mono tracking-wider flex items-center gap-1.5">
                      <Mail className="h-3.5 w-3.5" />
                      DRAFTED EMAIL REPLY
                    </span>
                    <div className="bg-slate-950/80 p-4 rounded-xl border border-slate-850 text-xs text-slate-300 leading-relaxed font-mono whitespace-pre-wrap select-text">
                      {activeAudit.final_assistant_text || "No reply sent. Customer has been escalated."}
                    </div>
                  </div>

                  {/* Decision metadata / triage */}
                  <div className="bg-slate-950/60 p-4 rounded-xl border border-slate-850 space-y-3">
                    <span className="text-[10px] text-slate-400 font-mono tracking-wider block">EXPLAINABLE SIGNALS</span>
                    
                    <div className="text-[11px] space-y-2 font-mono">
                      <div className="flex justify-between">
                        <span className="text-slate-500">Preflight Escalation</span>
                        <span className={activeAudit.triage?.preflight_escalate ? 'text-amber-400' : 'text-slate-400'}>
                          {activeAudit.triage?.preflight_escalate ? 'YES' : 'NO'}
                        </span>
                      </div>
                      {activeAudit.triage?.preflight_escalate_reason && (
                        <p className="text-[9px] text-amber-500 pl-3 leading-normal border-l border-amber-500/30">
                          Reason: {activeAudit.triage.preflight_escalate_reason}
                        </p>
                      )}
                      <div className="flex justify-between border-t border-slate-900 pt-2">
                        <span className="text-slate-500">Total Tool Actions</span>
                        <span className="text-slate-200">{activeAudit.tool_event_count}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">Distinct Tools Called</span>
                        <span className="text-slate-200">{activeAudit.distinct_tool_count}</span>
                      </div>
                      <div className="flex justify-between border-t border-slate-900 pt-2">
                        <span className="text-slate-500">Forced Escalated</span>
                        <span className={activeAudit.forced_terminal_escalation ? 'text-amber-400' : 'text-slate-400'}>
                          {activeAudit.forced_terminal_escalation ? 'YES' : 'NO'}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">Terminal Repairs</span>
                        <span className="text-slate-200">{activeAudit.terminal_repairs_used || 0}</span>
                      </div>
                    </div>
                  </div>

                </div>
              ) : (
                <div className="flex-1 flex flex-col items-center justify-center p-8 text-center">
                  <div className="p-3 bg-slate-950/60 rounded-full border border-slate-800 text-slate-500 mb-3">
                    <Activity className="h-6 w-6 animate-pulse" />
                  </div>
                  <h3 className="text-xs font-semibold text-slate-400">Await Resolution Record</h3>
                  <p className="text-[10px] text-slate-500 mt-1 max-w-[200px]">
                    Select a ticket and click run to inspect final outputs, drafted reply and triage confidence.
                  </p>
                </div>
              )}
            </aside>

          </div>
        )}

        {/* TAB 2: Database state visualizer */}
        {activeTab === 'database' && (
          <div className="flex-1 flex flex-col p-6 overflow-hidden">
            
            {/* DB Header */}
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                  <Database className="h-4 w-4 text-cyan-400" />
                  Mock State Engine Database
                </h2>
                <p className="text-[10px] text-slate-400">Simulates e-commerce store databases in-memory. Thread-safe mutations updates live.</p>
              </div>
              
              {/* Database Tab Nav */}
              <div className="flex bg-slate-900/60 p-1 rounded-lg border border-slate-800">
                {['orders', 'customers', 'products', 'replies', 'escalations', 'refunds'].map((tab) => (
                  <button
                    key={tab}
                    onClick={() => setDbTab(tab)}
                    className={`px-3 py-1 rounded text-[10px] font-mono font-bold transition-all ${
                      dbTab === tab ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20' : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {tab.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>

            {/* Dynamic Tables Viewer */}
            <div className="flex-1 border border-slate-800 rounded-xl bg-slate-900/10 overflow-hidden flex flex-col">
              
              {/* Orders Table */}
              {dbTab === 'orders' && (
                <div className="flex-1 overflow-auto">
                  <table className="w-full text-left border-collapse font-mono text-xs">
                    <thead className="bg-slate-900/80 sticky top-0 text-[10px] text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="p-3">Order ID</th>
                        <th className="p-3">Customer ID</th>
                        <th className="p-3">Product ID</th>
                        <th className="p-3">Amount</th>
                        <th className="p-3">Status</th>
                        <th className="p-3">Delivery Date</th>
                        <th className="p-3">Refund Status</th>
                        <th className="p-3">Order Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-850/40 text-slate-300">
                      {storeData.orders.map((o) => (
                        <tr key={o.order_id} className="hover:bg-slate-900/40">
                          <td className="p-3 font-semibold text-cyan-400">{o.order_id}</td>
                          <td className="p-3 text-slate-500">{o.customer_id}</td>
                          <td className="p-3 text-slate-500">{o.product_id}</td>
                          <td className="p-3 text-slate-200 font-bold">${o.amount}</td>
                          <td className="p-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] ${
                              o.status === 'delivered' ? 'text-emerald-400 bg-emerald-500/10' : o.status === 'cancelled' ? 'text-rose-400 bg-rose-500/10' : 'text-blue-400 bg-blue-500/10'
                            }`}>
                              {o.status}
                            </span>
                          </td>
                          <td className="p-3 text-slate-400">{o.delivery_date || 'N/A'}</td>
                          <td className="p-3">
                            {o.refund_status ? (
                              <span className="text-[10px] bg-rose-500/15 text-rose-400 border border-rose-500/20 px-2 py-0.5 rounded">
                                {o.refund_status.toUpperCase()}
                              </span>
                            ) : '-'}
                          </td>
                          <td className="p-3 text-[10px] text-slate-500 max-w-xs truncate" title={o.notes}>
                            {o.notes || '-'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Customers Table */}
              {dbTab === 'customers' && (
                <div className="flex-1 overflow-auto">
                  <table className="w-full text-left border-collapse font-mono text-xs">
                    <thead className="bg-slate-900/80 sticky top-0 text-[10px] text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="p-3">Customer ID</th>
                        <th className="p-3">Name</th>
                        <th className="p-3">Email Address</th>
                        <th className="p-3">Tier</th>
                        <th className="p-3">Total Orders</th>
                        <th className="p-3">Total Spent</th>
                        <th className="p-3">Member Since</th>
                        <th className="p-3">Profile Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-850/40 text-slate-300">
                      {storeData.customers.map((c) => (
                        <tr key={c.customer_id} className="hover:bg-slate-900/40">
                          <td className="p-3 font-semibold text-cyan-400">{c.customer_id}</td>
                          <td className="p-3 text-slate-200">{c.name}</td>
                          <td className="p-3 text-slate-400">{c.email}</td>
                          <td className="p-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] ${
                              c.tier === 'vip' ? 'text-amber-400 bg-amber-500/10' : c.tier === 'premium' ? 'text-blue-400 bg-blue-500/10' : 'text-slate-400 bg-slate-500/10'
                            }`}>
                              {c.tier}
                            </span>
                          </td>
                          <td className="p-3 text-slate-300">{c.total_orders}</td>
                          <td className="p-3 text-emerald-400 font-bold">${c.total_spent}</td>
                          <td className="p-3 text-slate-550">{c.member_since}</td>
                          <td className="p-3 text-[10px] text-slate-500 max-w-xs truncate" title={c.notes}>
                            {c.notes || '-'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Products Table */}
              {dbTab === 'products' && (
                <div className="flex-1 overflow-auto">
                  <table className="w-full text-left border-collapse font-mono text-xs">
                    <thead className="bg-slate-900/80 sticky top-0 text-[10px] text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="p-3">Product ID</th>
                        <th className="p-3">Product Name</th>
                        <th className="p-3">Category</th>
                        <th className="p-3">Price</th>
                        <th className="p-3">Warranty</th>
                        <th className="p-3">Return Window</th>
                        <th className="p-3">Returnable</th>
                        <th className="p-3">Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-850/40 text-slate-300">
                      {storeData.products.map((p) => (
                        <tr key={p.product_id} className="hover:bg-slate-900/40">
                          <td className="p-3 font-semibold text-cyan-400">{p.product_id}</td>
                          <td className="p-3 text-slate-200">{p.name}</td>
                          <td className="p-3 text-slate-450">{p.category}</td>
                          <td className="p-3 text-slate-300 font-bold">${p.price}</td>
                          <td className="p-3 text-slate-300">{p.warranty_months} Months</td>
                          <td className="p-3 text-slate-300">{p.return_window_days} Days</td>
                          <td className="p-3 text-slate-450">{p.returnable ? 'YES' : 'NO'}</td>
                          <td className="p-3 text-[10px] text-slate-500 max-w-xs truncate" title={p.notes}>
                            {p.notes || '-'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Replies Log */}
              {dbTab === 'replies' && (
                <div className="flex-1 overflow-auto p-4 space-y-3 bg-slate-950/40">
                  {storeData.replies.length === 0 ? (
                    <div className="text-center py-12 text-slate-500">No mock communication replies sent yet in this session.</div>
                  ) : (
                    storeData.replies.map((rep, idx) => (
                      <div key={idx} className="bg-slate-900/60 p-4 rounded-lg border border-slate-800 max-w-2xl font-mono text-xs">
                        <div className="flex items-center justify-between mb-2 pb-2 border-b border-slate-850">
                          <span className="text-cyan-400 font-bold">Ticket: {rep.ticket_id}</span>
                          <span className="text-[10px] text-slate-500">Message ID: {rep.message_id}</span>
                        </div>
                        <p className="text-slate-300 whitespace-pre-wrap leading-relaxed">{rep.message}</p>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Escalations Log */}
              {dbTab === 'escalations' && (
                <div className="flex-1 overflow-auto p-4 space-y-3 bg-slate-950/40">
                  {storeData.escalations.length === 0 ? (
                    <div className="text-center py-12 text-slate-500">No mock escalations logged yet in this session.</div>
                  ) : (
                    storeData.escalations.map((esc, idx) => (
                      <div key={idx} className="bg-slate-900/60 p-4 rounded-lg border border-slate-800 max-w-2xl font-mono text-xs">
                        <div className="flex items-center justify-between mb-2 pb-2 border-b border-slate-850">
                          <span className="text-amber-400 font-bold">Escalation ID: {esc.escalation_id}</span>
                          <div className="flex gap-2">
                            <span className="text-[10px] bg-slate-850 text-slate-400 px-2 py-0.5 rounded">Ticket: {esc.ticket_id}</span>
                            <span className="text-[10px] bg-rose-500/10 text-rose-400 border border-rose-500/20 px-2 py-0.5 rounded">PRIORITY: {esc.priority.toUpperCase()}</span>
                          </div>
                        </div>
                        <p className="text-slate-300 leading-normal"><span className="text-slate-500">Reason Summary:</span> {esc.summary}</p>
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Refunds Log */}
              {dbTab === 'refunds' && (
                <div className="flex-1 overflow-auto p-4 space-y-3 bg-slate-950/40">
                  {storeData.refunds.length === 0 ? (
                    <div className="text-center py-12 text-slate-500">No mock transactions refunded yet in this session.</div>
                  ) : (
                    storeData.refunds.map((rf, idx) => (
                      <div key={idx} className="bg-slate-900/60 p-4 rounded-lg border border-slate-800 max-w-xl font-mono text-xs">
                        <div className="flex items-center justify-between">
                          <div>
                            <span className="text-emerald-400 font-bold block">Refund ID: {rf.refund_id}</span>
                            <span className="text-[10px] text-slate-500">Order Ref: {rf.order_id}</span>
                          </div>
                          <span className="text-sm font-bold text-emerald-400 font-mono">${rf.amount}</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

            </div>
          </div>
        )}

        {/* TAB 3: Audits & Flags history list */}
        {activeTab === 'audits' && (
          <div className="flex-1 flex flex-col p-6 overflow-hidden">
            <div className="mb-4">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <FileCheck className="h-4 w-4 text-cyan-400" />
                Latest Processed Audits & Decisions
              </h2>
              <p className="text-[10px] text-slate-400">Stores audit evaluations matching the `audit_log.json` dataset. Detects execution anomalies automatically.</p>
            </div>

            <div className="flex-1 border border-slate-800 rounded-xl bg-slate-900/10 overflow-hidden flex flex-col">
              <div className="flex-1 overflow-auto">
                {auditHistory.length === 0 ? (
                  <div className="text-center py-20 text-slate-500 text-xs font-mono">
                    No decision records parsed. Run an autonomous ticket to populate history.
                  </div>
                ) : (
                  <table className="w-full text-left border-collapse font-mono text-xs">
                    <thead className="bg-slate-900/80 sticky top-0 text-[10px] text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="p-3">Ticket ID</th>
                        <th className="p-3">Outcome</th>
                        <th className="p-3">Model</th>
                        <th className="p-3">Tool Count</th>
                        <th className="p-3">Reply Sent</th>
                        <th className="p-3">Rule Confidence</th>
                        <th className="p-3">Exceptions / Flags</th>
                        <th className="p-3">Finished Time</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-850/40 text-slate-300">
                      {auditHistory.map((h) => (
                        <tr key={h.ticket_id} className="hover:bg-slate-900/40">
                          <td className="p-3 font-semibold text-cyan-400">{h.ticket_id}</td>
                          <td className="p-3">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                              h.outcome === 'resolved' ? 'text-emerald-400 bg-emerald-500/10' : 'text-amber-400 bg-amber-500/10'
                            }`}>
                              {h.outcome.toUpperCase()}
                            </span>
                          </td>
                          <td className="p-3 text-slate-500">{h.model}</td>
                          <td className="p-3 text-slate-300">{h.tool_event_count} ({h.distinct_tool_count} unique)</td>
                          <td className="p-3">{h.customer_reply_sent ? 'YES' : 'NO'}</td>
                          <td className="p-3 text-cyan-400 font-bold">{Math.round(h.rule_based_confidence * 100)}%</td>
                          <td className="p-3">
                            {h.rule_flags ? (
                              <div className="flex gap-1">
                                {h.rule_flags.map((fl, idx) => (
                                  <span key={idx} className="text-[9px] bg-rose-500/10 text-rose-400 border border-rose-500/20 px-1.5 py-0.5 rounded">
                                    {fl}
                                  </span>
                                ))}
                              </div>
                            ) : '-'}
                          </td>
                          <td className="p-3 text-slate-500">{new Date(h.finished_at).toLocaleString()}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          </div>
        )}

        {/* TAB 4: Knowledge base Markdown viewer */}
        {activeTab === 'kb' && (
          <div className="flex-1 flex flex-col p-6 overflow-hidden">
            <div className="mb-4">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <FileText className="h-4 w-4 text-cyan-400" />
                Apex Support Knowledge Base (Reference Manual)
              </h2>
              <p className="text-[10px] text-slate-400">Authoritative customer commitments parsed as chunks by the BM25 local index.</p>
            </div>

            <div className="flex-1 border border-slate-800 rounded-xl bg-slate-900/10 p-6 overflow-y-auto font-sans leading-relaxed text-slate-300 max-w-4xl space-y-6 select-text">
              
              <section className="border-b border-slate-850 pb-4">
                <h3 className="text-sm font-bold text-white mb-2 tracking-wide font-mono">§1. Return Policy</h3>
                <ul className="list-disc pl-5 text-xs space-y-1.5 text-slate-400">
                  <li><strong className="text-slate-350">Standard Return Window:</strong> 30 days from date of delivery. Items must be unused and in original packaging.</li>
                  <li><strong className="text-slate-350">Electronics Accessories:</strong> Extended 60-day return window applies.</li>
                  <li><strong className="text-slate-350">High-Value Electronics:</strong> Strict 15-day return window only.</li>
                  <li><strong className="text-slate-350">Online Registration block:</strong> Items registered online after purchase are non-returnable (unless wrong variant/arrival damage occurred).</li>
                  <li><strong className="text-slate-350">Wrong Item / Damage:</strong> Full refund or replacement regardless of window. Requires photo proof.</li>
                </ul>
              </section>

              <section className="border-b border-slate-850 pb-4">
                <h3 className="text-sm font-bold text-white mb-2 tracking-wide font-mono">§2. Refund Policy</h3>
                <ul className="list-disc pl-5 text-xs space-y-1.5 text-slate-400">
                  <li>Refunds require authoritative approval via <code className="font-mono text-cyan-400 bg-slate-900 px-1 py-0.5 rounded text-[10px]">check_refund_eligibility</code>.</li>
                  <li>Standard bank posting time is 5-7 business days.</li>
                  <li><strong className="text-slate-350">Customer Tiers:</strong> Premium tier allows agents to accept borderline 1-3 day exceptions. VIP tier supports pre-approved exceptions noted on file.</li>
                </ul>
              </section>

              <section className="border-b border-slate-850 pb-4">
                <h3 className="text-sm font-bold text-white mb-2 tracking-wide font-mono">§3. Warranty Policy</h3>
                <ul className="list-disc pl-5 text-xs space-y-1.5 text-slate-400">
                  <li>Covers manufacturing defects only. Standard warranty period: 12 months for electronics, 24 months for home appliances.</li>
                  <li>All warranty claims must be escalated to the specialized warranty review team. Agents do not close warranty refunds autonomously.</li>
                </ul>
              </section>

              <section className="border-b border-slate-850 pb-4">
                <h3 className="text-sm font-bold text-white mb-2 tracking-wide font-mono">§4. Order Cancellation</h3>
                <ul className="list-disc pl-5 text-xs space-y-1.5 text-slate-400">
                  <li>Orders can be cancelled free of charge if status is <span className="text-blue-400 font-semibold font-mono">processing</span>.</li>
                  <li>Orders in <span className="text-emerald-400 font-semibold font-mono">shipped</span> or <span className="text-slate-400 font-semibold font-mono">delivered</span> status cannot be cancelled.</li>
                </ul>
              </section>

              <section className="border-b border-slate-850 pb-4">
                <h3 className="text-sm font-bold text-white mb-2 tracking-wide font-mono">§5. Exchange Policy</h3>
                <ul className="list-disc pl-5 text-xs space-y-1.5 text-slate-400">
                  <li>Exchanges are subject to inventory stock. If item is out of stock, a refund is issued instead.</li>
                </ul>
              </section>

              <section className="border-b border-slate-850 pb-4">
                <h3 className="text-sm font-bold text-white mb-2 tracking-wide font-mono">§7. Escalation Thresholds</h3>
                <p className="text-xs text-slate-400 mb-1.5">Always escalate tickets to specialized human review under these circumstances:</p>
                <ul className="list-disc pl-5 text-xs space-y-1.5 text-slate-400">
                  <li>Refund amount exceeds $200.</li>
                  <li>Threatening disputes, litigation, chargeback notices.</li>
                  <li>Customer requests a replacement (not refund) for a damaged item.</li>
                  <li>Agent confidence metric score drops below 60%.</li>
                </ul>
              </section>

            </div>
          </div>
        )}

      </main>

    </div>
  );
}
