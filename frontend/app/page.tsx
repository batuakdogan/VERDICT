"use client";
import { useState, useEffect, useRef } from "react";
import {
  ArrowRight,
  BookOpen,
  Files,
  FlaskConical,
  ChartNoAxesCombined,
  History,
  PanelLeft,
  RotateCcw,
  FileText,
  ChevronRight,
  Menu,
  X,
  ArrowUpRight,
  Scale,
  LockKeyhole,
  Check,
  ShieldCheck,
  Globe,
  CalendarClock,
  RefreshCw,
  ReceiptText,
  ChevronDown,
  ListFilter,
} from "lucide-react";
import { Button as B } from "../components/ui/button";
import {
  api,
  titles,
  rules,
  statuses,
  severity,
  Finding,
  Entry,
  Run,
  Policy,
  Rule,
  Badge,
  policyText,
  readable,
  methodName,
  mode,
} from "./shared";
import { Playground, Evaluations } from "./reports";

const nav = [
  "Contracts",
  "Playbooks",
  "Playground",
  "Evaluations",
  "Review History",
];
const icons = [Files, BookOpen, FlaskConical, ChartNoAxesCombined, History];
const github = "https://github.com/batuakdogan/VERDICT";
const topics: Record<string, typeof Scale> = {
  payment: ReceiptText,
  liability: Scale,
  termination: CalendarClock,
  law: Globe,
  renewal: RefreshCw,
};
import { Research } from "./reports";
function Logo() {
  return (
    <a href="#" className="logo">
      Verdict<sup>¶</sup>
    </a>
  );
}
type Item = { raw: string; run: Run };
type Route = { screen: string; key: string };
function route(): Route {
  const [screen, key] = location.hash.slice(1).split("/");
  return {
    screen:
      [...nav, "Review"].find((n) => encodeURIComponent(n) === screen) || "",
    key: Object.hasOwn(titles, key) ? key : "saas",
  };
}
export default function Page() {
  const [{ screen, key }, setRoute] = useState<Route>({
    screen: "",
    key: "saas",
  });
  const [items, setItems] = useState<Record<string, Item>>({}),
    [events, setEvents] = useState<Entry[]>([]),
    [books, setBooks] = useState<Policy[]>([]),
    [live, setLive] = useState(false);
  const [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [busy, setBusy] = useState(false),
    [collapse, setCollapse] = useState(false),
    [menu, setMenu] = useState(false);
  const [topic, select] = useState("payment"),
    [edit, setEdit] = useState(""),
    [decision, setDecision] = useState(""),
    [latest, setLatest] = useState("");
  const started = useRef(false),
    modal = useRef<HTMLDialogElement>(null);
  const item = items[key],
    run = item?.run,
    home = !screen;
  function go(page: string, id = key) {
    location.hash = page + "/" + id;
    setMenu(false);
  }
  async function perform(fn: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Connection failed");
    } finally {
      setBusy(false);
    }
  }
  async function init() {
    let session;
    let fresh = false;
    try {
      session = await api("workspaces/current");
    } catch (e) {
      if ((e as Error).message !== "Session expired") throw e;
      session = await api("demo/sessions", null);
      fresh = true;
    }
    const activity = fresh
      ? Promise.resolve({ latest: {}, events: [] })
      : api("activity");
    const primary = route().key;
    async function loadSample(k: string) {
      const [doc, state] = await Promise.all([
        api("documents/samples/" + k, null),
        activity,
      ]);
      const review =
        state.latest[k] ??
        (await api("reviews", { document: doc.id, offline: true }));
      setItems((prev) => ({ ...prev, [k]: { raw: doc.raw, run: review } }));
    }
    await Promise.all([
      api("playbooks").then((info) => {
        setBooks(info.playbooks);
        setLive(info.live_enabled);
      }),
      activity.then((state) => setEvents(state.events)),
      loadSample(primary),
    ]);
    await Promise.all(
      Object.keys(titles)
        .filter((k) => k !== primary)
        .map(loadSample),
    );
    setTimeout(
      () => {
        setError("Session expired");
        setItems({});
        setEvents([]);
      },
      Math.max(0, Date.parse(session.expires_at) - Date.now()),
    );
  }
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const change = () => {
      setRoute(route());
      setNotice("");
      setMenu(false);
      window.scrollTo(0, 0);
      document.querySelector(".shell main")?.scrollTo(0, 0);
    };
    change();
    window.addEventListener("hashchange", change);
    void perform(init);
  }, []);
  useEffect(() => {
    setLatest("");
    select("payment");
  }, [key]);
  useEffect(() => {
    if (notice) {
      const t = setTimeout(() => setNotice(""), 4200);
      return () => clearTimeout(t);
    }
  }, [notice]);
  function show(type: string) {
    setDecision(type);
    modal.current?.showModal();
  }
  async function refresh() {
    setEvents((await api("activity")).events);
  }
  function update(form: FormData, editRule = edit) {
    const edit = editRule;
    void perform(async () => {
      const previous = run.findings.find((f) => f.rule === edit)!;
      const rule = run.policy.rules[edit];
      const change = {
        severity: form.get("severity"),
        required: form.has("required"),
        ...(rule.days ? { days: Number(form.get("days")) } : {}),
        ...(rule.jurisdiction
          ? { jurisdiction: form.get("jurisdiction") }
          : {}),
      };
      const next = await api("reviews/" + run.id + "/recalculate", {
        changes: { [edit]: change },
      });

      const current = next.findings.find((f: Finding) => f.rule === edit);
      setItems((prev) => ({ ...prev, [key]: { ...item, run: next } }));
      const msg =
        rules[edit] +
        ": " +
        statuses[previous.status] +
        " → " +
        statuses[current.status] +
        " · " +
        next.provenance.attempts +
        " additional AI calls";
      setLatest(msg);
      if (!home) setNotice(msg);
      modal.current?.close();
      select(edit);
    });
  }
  function nominate(id: string) {
    void perform(async () => {
      await api("feedback/" + id + "/candidate", null);
      await refresh();
      setNotice("Candidate saved · Pending human verification");
    });
  }
  function submit(data: FormData) {
    void perform(async () => {
      const event = await api("reviews/" + run.id + "/feedback/" + topic, {
        action: decision,
        reason: data.get("reason") || "",
        ...(decision === "correct"
          ? {
              correction: {
                status: data.get("status"),
                severity: data.get("severity"),
                explanation: data.get("reason"),
              },
            }
          : {}),
      });
      await refresh();
      modal.current?.close();
      setNotice("Decision recorded in Review History");
      if (event.action === "correct") go("Review History");
    });
  }
  const finding = run?.findings.find((f) => f.rule === topic);
  function modify(t: string) {
    setEdit(t);
    show("policy");
  }
  const review = item ? (
    <Review key={key} {...{ item, topic, select, modify, show, events }} />
  ) : (
    <Skeleton />
  );
  const selector = (
    <select
      aria-label="Contract"
      value={key}
      onChange={(e) => go(screen || "Review", e.target.value)}
    >
      {Object.keys(titles).map((k) => (
        <option key={k} value={k}>
          {titles[k]}
        </option>
      ))}
    </select>
  );
  const workspace = (
    <div className="frame">
      <div className="bar">
        <FileText className="blue" />
        {selector}
        <span className="sub desktop">/</span>
        <span className="desktop">Contract review</span>
        <span className="grow" />
        <span className="sub desktop">{run && mode(run)}</span>
        <button onClick={() => go("Playbooks")} className="book">
          <BookOpen />
          {run?.policy.name || "Standard"} playbook
          <ChevronDown />
        </button>
      </div>
      {review}
    </div>
  );
  return (
    <>
      {home ? (
        <main className="landing">
          <header>
            <Logo />
            <nav>
              <a href="#Contracts/saas">Contracts</a>
              <a href="#Playground/saas">Playground</a>
              <a href="#Evaluations/saas">Evaluations</a>
            </nav>
            <a href={github} target="_blank" rel="noopener noreferrer">
              GitHub ↗
            </a>
          </header>
          <section className="spread">
            <div>
              <h1>Contract review, with the evidence attached.</h1>
              <p>
                Verdict is an open-source tool for reviewing contracts against
                company policies and evaluating the reliability of AI-generated
                findings.
              </p>
              <button className="explore" onClick={() => go("Review", "saas")}>
                Explore a contract <ArrowUpRight />
              </button>
            </div>
            {run ? (
              <Excerpt
                run={run}
                busy={busy}
                change={(days) => {
                  const form = new FormData();
                  form.set("days", String(days));
                  form.set("severity", run.policy.rules.payment.severity);
                  if (run.policy.rules.payment.required)
                    form.set("required", "on");
                  update(form, "payment");
                }}
              />
            ) : (
              <Skeleton />
            )}
          </section>
          <Research />
          <footer>
            <a href={github} target="_blank" rel="noopener noreferrer">
              GitHub ↗
            </a>
            <span>Built by Batu Akdoğan</span>Experimental review assistant ·
            Not legal advice
          </footer>
        </main>
      ) : (
        <div
          className={
            "shell " + (collapse ? "compact " : "") + (menu ? "opened" : "")
          }
        >
          {menu && (
            <button
              className="scrim"
              aria-label="Dismiss menu"
              onClick={() => setMenu(false)}
            />
          )}
          <aside
            onKeyDown={(e) => {
              if (e.key === "Escape") setMenu(false);
            }}
          >
            <div className="row">
              <Logo />
              <button
                aria-label="Collapse sidebar"
                onClick={() => {
                  setCollapse(!collapse);
                  setMenu(false);
                }}
              >
                <PanelLeft />
              </button>
            </div>
            {nav.map((n, i) => {
              const Icon = icons[i];
              return (
                <button
                  key={n}
                  aria-label={n}
                  title={n}
                  className={
                    screen === n || (screen === "Review" && i === 0)
                      ? "active"
                      : ""
                  }
                  onClick={() => go(n)}
                >
                  <Icon />
                  <span>{n}</span>
                </button>
              );
            })}
            <div className="grow" />
            <button aria-label="Reset demo" onClick={() => show("reset")}>
              <RotateCcw />
              <span>Reset demo</span>
            </button>
            <div className="guest">
              <LockKeyhole />
              <span>
                Guest workspace<small>Private · Temporary</small>
              </span>
            </div>
          </aside>
          <main>
            <button
              aria-expanded={menu}
              aria-label="Toggle navigation"
              className="mobile toggle"
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}{" "}
              <span className="logo">
                Verdict<sup>¶</sup>
              </span>
            </button>
            {screen === "Review" ? (
              workspace
            ) : (
              <div className="content">
                <div className="row">
                  <h1>{screen}</h1>
                  {screen === "Playbooks" && selector}
                </div>
                {screen === "Contracts" ? (
                  <>
                    <p>
                      Choose a synthetic contract to inspect its evidence and
                      review the findings.
                    </p>
                    <div className="indexHead">
                      <span>Document</span>
                      <span>Review results</span>
                    </div>
                    {Object.keys(titles).map((k) => {
                      const r = items[k]?.run;
                      return r ? (
                        <button
                          className="contract panel"
                          key={k}
                          onClick={() => {
                            select("payment");
                            go("Review", k);
                          }}
                        >
                          <FileText className="blue" />
                          <div className="grow">
                            <h3>{titles[k]}</h3>
                            <small>
                              {mode(r)} · {r.status} · {r.findings.length}{" "}
                              findings
                            </small>
                          </div>
                          <div className="row">
                            {[...new Set(r.findings.map((f) => f.status))].map(
                              (s) => (
                                <span className="row" key={s}>
                                  {
                                    r.findings.filter((f) => f.status === s)
                                      .length
                                  }
                                  <Badge s={s} />
                                </span>
                              ),
                            )}
                          </div>
                          <ChevronRight />
                        </button>
                      ) : (
                        <Skeleton key={k} />
                      );
                    })}
                  </>
                ) : screen === "Playbooks" ? (
                  <>
                    <p>
                      Adjust rules for this contract. Each change creates a new
                      review from verified facts.
                    </p>
                    {latest && (
                      <div className="success" role="status">
                        {latest}
                      </div>
                    )}
                    {run && (
                      <div className="panel">
                        <h3 className="cap">{run.policy.name} playbook</h3>
                        <div className="policy headings">
                          <span>Rule</span>
                          <span>Requirement</span>
                          <span>Severity</span>
                          <span>Result</span>
                          <span>Edit</span>
                        </div>
                        {Object.keys(rules)
                          .map((k) => [k, run.policy.rules[k]] as const)
                          .map(([k, r]) => (
                            <button
                              key={k}
                              className="policy editable"
                              onClick={() => modify(k)}
                            >
                              <b>{rules[k]}</b>
                              <span>{policyText(k, r)}</span>
                              <span className="cap">{r.severity}</span>
                              <Badge
                                s={
                                  run.findings.find((f) => f.rule === k)!.status
                                }
                              />
                              <ChevronRight />
                            </button>
                          ))}
                      </div>
                    )}
                    <B onClick={() => go("Review")}>
                      View review <ArrowRight />
                    </B>
                  </>
                ) : screen === "Evaluations" ? (
                  <Evaluations />
                ) : screen === "Playground" ? (
                  <Playground {...{ books, live }} />
                ) : (
                  <>
                    <p>
                      Original findings and reviewer decisions in this guest
                      session.
                    </p>
                    {!events.length && (
                      <div className="panel">
                        No decisions yet. Open a contract to review its
                        findings.
                      </div>
                    )}
                    {events.map((e) => (
                      <article key={e.id} className="panel">
                        <small>
                          {titles[e.sample] || "Playground"} ·{" "}
                          {new Date(e.created_at).toLocaleString()}
                        </small>
                        <h3>
                          {rules[e.rule]} ·{" "}
                          {
                            (
                              {
                                correct: "Corrected",
                                approve: "Approved",
                                reject: "Rejected",
                              } as Record<string, string>
                            )[e.action]
                          }
                        </h3>
                        <div className="row decision">
                          Original <Badge s={e.original.status} />
                          {e.correction && (
                            <>
                              <ArrowRight />
                              <Badge s={e.correction.status} />
                              {e.correction.severity}
                            </>
                          )}
                        </div>
                        <p>{e.reason}</p>
                        <details>
                          <summary>Original finding</summary>
                          {readable(e.original.explanation)}
                          <blockquote>
                            {e.original.evidence[0]?.quote}
                          </blockquote>
                        </details>
                        {e.candidate ? (
                          <div className="success">
                            Candidate · Pending human verification
                          </div>
                        ) : (
                          e.correction && (
                            <B disabled={busy} onClick={() => nominate(e.id)}>
                              Create evaluation candidate
                            </B>
                          )
                        )}
                      </article>
                    ))}
                  </>
                )}
              </div>
            )}
          </main>
        </div>
      )}
      <dialog ref={modal} onClose={() => setDecision("")}>
        <form
          key={decision + edit}
          onSubmit={(e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            if (decision === "reset") {
              void perform(async () => {
                await api("demo/reset", null);
                location.reload();
              });
            } else decision === "policy" ? update(data) : submit(data);
          }}
        >
          <div className="row">
            <h2 className="cap">
              {decision === "reset"
                ? "Reset demo"
                : decision === "policy"
                  ? rules[edit]
                  : decision + " finding"}
            </h2>
            <button
              type="button"
              aria-label="Close"
              onClick={() => modal.current?.close()}
            >
              <X />
            </button>
          </div>
          {decision === "reset" ? (
            <p>
              Start a new session? You will lose access to this workspace and
              its decisions.
            </p>
          ) : decision === "policy" && run ? (
            <RuleFields rule={run.policy.rules[edit]} />
          ) : (
            finding && (
              <>
                <p>
                  {rules[topic]} · {statuses[finding.status]}
                </p>
                {decision === "correct" && (
                  <>
                    <label>
                      Classification
                      <select name="status" defaultValue={finding.status}>
                        {Object.entries(statuses).map(([s, v]) => (
                          <option key={s} value={s}>
                            {v}
                          </option>
                        ))}
                      </select>
                    </label>
                    <Severity value={finding.severity} />
                  </>
                )}
                <label>
                  Reason {decision === "approve" ? "(optional)" : ""}
                  <input
                    name="reason"
                    maxLength={800}
                    required={decision !== "approve"}
                    pattern=".*\S.*"
                  />
                </label>
              </>
            )
          )}
          {error && <p role="alert">{error}</p>}
          <B disabled={busy}>
            {decision === "reset"
              ? "Start new session"
              : decision === "policy"
                ? "Apply changes"
                : "Save decision"}
          </B>
        </form>
      </dialog>
      {error ? (
        <div className="toast" role="alert">
          {error}
          <B onClick={() => location.reload()}>Reload</B>
        </div>
      ) : (
        notice && (
          <div className="toast" role="status">
            <Check />
            {notice}
          </div>
        )
      )}
    </>
  );
}
function Severity({ value }: { value: string }) {
  return (
    <label>
      Severity
      <select name="severity" defaultValue={value}>
        {severity.map((s) => (
          <option key={s}>{s}</option>
        ))}
      </select>
    </label>
  );
}
function RuleFields({ rule: r }: { rule: Rule }) {
  return (
    <>
      {r.days && (
        <label>
          Threshold in days
          <input
            name="days"
            type="number"
            defaultValue={r.days}
            required
            min={1}
            max={365}
          />
        </label>
      )}
      {r.jurisdiction && (
        <label>
          Jurisdiction
          <select name="jurisdiction" defaultValue={r.jurisdiction}>
            {["england_wales", "new_york", "delaware"].map((j) => (
              <option key={j} value={j}>
                {readable(j)}
              </option>
            ))}
          </select>
        </label>
      )}
      <Severity value={r.severity} />
      <label className="row">
        <input type="checkbox" name="required" defaultChecked={r.required} />
        Required
      </label>
    </>
  );
}
function Skeleton() {
  return (
    <div className="animate-pulse p-10" role="status">
      Loading workspace…
      {[1, 2, 3].map((n) => (
        <div key={n} className="my-6 h-5 rounded bg-slate-100" />
      ))}
    </div>
  );
}
function Review({
  item,
  topic,
  select,
  modify,
  show,
  events,
}: {
  item: Item;
  topic: string;
  select: (t: string) => void;
  modify: (t: string) => void;
  show: (t: string) => void;
  events: Entry[];
}) {
  const { raw, run } = item;
  const [status, filter] = useState(""),
    [level, setLevel] = useState(""),
    [tab, setTab] = useState("Findings"),
    [filters, setFilters] = useState(false);
  const doc = useRef<HTMLDivElement>(null),
    list = useRef<HTMLDivElement>(null);
  const visible = run.findings.filter(
    (f) => (!status || f.status === status) && (!level || level === f.severity),
  );
  function jump(t: string, index = 0) {
    const root = doc.current!,
      el = root.querySelector<HTMLElement>(
        '[data-rule="' + t + '"][data-index="' + index + '"]',
      );
    if (el)
      root.scrollTo({
        top: el.offsetTop - root.clientHeight * 0.28,
        behavior: "smooth",
      });
  }
  function choose(t: string, fromDoc = false, index = 0) {
    select(t);
    if (fromDoc) {
      filter("");
      setLevel("");
      setTab("Findings");
    } else setTab("Source");
    requestAnimationFrame(() => {
      if (!fromDoc) jump(t, index);
      const root = list.current!,
        el = root.querySelector<HTMLElement>("#f-" + t);
      if (el) root.scrollTo({ top: el.offsetTop - 10, behavior: "smooth" });
    });
  }
  const chars = Array.from(raw);
  const parts = run.findings
    .flatMap((f) => f.evidence.map((e, i) => ({ ...e, f, i })))
    .sort((a, b) => a.start - b.start);
  let pos = 0;
  return (
    <>
      <div className="mobile tabs">
        {["Source", "Findings"].map((t) => (
          <button
            className={tab === t ? "active" : ""}
            key={t}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>
      <div className="split">
        <div
          ref={doc}
          className={"paper " + (tab === "Findings" ? "hide" : "")}
        >
          {raw.split("\n").map((line, i) => {
            const start = pos;
            pos += Array.from(line).length + 1;
            if (!line) return null;
            const hits = parts.filter(
              (e) => e.start < pos - 1 && e.end > start,
            );
            if (i === 0) return <h2 key={i}>{line.toLowerCase()}</h2>;
            if (/^\d+\. /.test(line)) return <h3 key={i}>{line}</h3>;
            let cursor = start;
            const fragments = hits.map((hit) => {
              const left = Math.max(cursor, hit.start),
                right = Math.min(pos - 1, hit.end);
              if (right <= left) return null;
              const prefix = chars.slice(cursor, left).join("");
              cursor = right;
              return (
                <span key={hit.f.rule + hit.i}>
                  {prefix}
                  <button
                    className={
                      "passage " +
                      hit.f.status +
                      (topic === hit.f.rule ? " selected" : "")
                    }
                    data-rule={hit.f.rule}
                    data-index={hit.i}
                    onClick={() => choose(hit.f.rule, true)}
                  >
                    {chars.slice(left, right).join("")}
                  </button>
                </span>
              );
            });
            return (
              <p key={i}>
                {fragments}
                {chars.slice(cursor, pos - 1).join("")}
              </p>
            );
          })}
        </div>
        <section className={"findings " + (tab === "Source" ? "hide" : "")}>
          <div className="row">
            <h2>
              Findings <span>{run.findings.length}</span>
            </h2>
            <button className="book" onClick={() => setFilters(!filters)}>
              <ListFilter />
              Filter{status || level ? " •" : ""}
            </button>
          </div>
          {filters && (
            <div className="row filters">
              <select
                aria-label="Status"
                value={status}
                onChange={(e) => filter(e.target.value)}
              >
                <option value="">All statuses</option>
                {Object.entries(statuses).map(([k, v]) => (
                  <option value={k} key={k}>
                    {v}
                  </option>
                ))}
              </select>
              <select
                aria-label="Severity filter"
                value={level}
                onChange={(e) => setLevel(e.target.value)}
              >
                <option value="">All severities</option>
                {severity.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
          )}
          <div ref={list} className="list">
            {!visible.length && <p>No matching findings.</p>}
            {visible.map((f) => {
              const t = f.rule,
                Icon = topics[t],
                open = t === topic,
                record = events.find(
                  (e) => e.review === run.id && e.rule === t,
                );
              return (
                <article
                  key={t}
                  id={"f-" + t}
                  className={"finding " + (open ? "expanded" : "")}
                >
                  <button
                    aria-expanded={open}
                    className="findingTitle"
                    onClick={() => (open ? select("") : choose(t))}
                  >
                    <Icon />
                    {rules[t]}
                    <span className="grow" />
                    <Badge s={f.status} />
                    <ChevronDown className={open ? "rotate-180" : ""} />
                  </button>
                  {open && (
                    <div className="inside">
                      <small className="cap">
                        {f.severity} severity · {methodName(f.method)}
                      </small>
                      <p>{readable(f.explanation)}</p>
                      <button className="rule" onClick={() => modify(t)}>
                        <BookOpen /> {policyText(t, run.policy.rules[t])}
                        <ChevronRight />
                      </button>
                      {f.evidence.map((e, i) => (
                        <button
                          key={i}
                          className="quote"
                          onClick={() => choose(t, false, i)}
                        >
                          {e.spans?.[0]?.page && (
                            <small>Page {e.spans[0].page} · </small>
                          )}
                          <span>“{e.quote}”</span>
                        </button>
                      ))}
                      <small className="row">
                        <ShieldCheck />
                        {f.verification === "exact"
                          ? "Exact quote verified"
                          : f.verification === "rejected"
                            ? "Quotation could not be verified"
                            : "No verified quotation"}
                      </small>
                      <h4>Suggested revision</h4>
                      <p>{readable(f.suggested_revision)}</p>
                      {record && (
                        <div className="success">
                          Recorded ·{" "}
                          {
                            {
                              approve: "Approved",
                              reject: "Rejected",
                              correct: "Corrected",
                            }[record.action as "approve" | "reject" | "correct"]
                          }
                        </div>
                      )}
                      <div className="row">
                        {["approve", "reject", "correct"].map((a) => (
                          <B
                            variant={a === "approve" ? "default" : "outline"}
                            key={a}
                            onClick={() => show(a)}
                            className="cap"
                          >
                            {a}
                          </B>
                        ))}
                      </div>
                    </div>
                  )}
                </article>
              );
            })}
          </div>
          <small className="foot">
            {mode(run)} · Synthetic · Not legal advice
          </small>
        </section>
      </div>
    </>
  );
}

function Excerpt({
  run,
  busy,
  change,
}: {
  run: Run;
  busy: boolean;
  change: (d: number) => void;
}) {
  const f = run.findings.find((x) => x.rule === "payment")!;
  const limit = run.policy.rules.payment.days!;
  const [before, after] = f.evidence[0].quote
    .replace(/^2\.1 /, "")
    .split("45 days");
  const over = f.status === "VIOLATION";
  const annotation = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const root = annotation.current!;
    const draw = () => {
      const { left, top } = root.getBoundingClientRect();
      const mark = root.querySelector("mark")!.getBoundingClientRect();
      const note = root.querySelector(".margin")!.getBoundingClientRect();
      const x = mark.left - left + mark.width / 2,
        y = mark.bottom - top;
      const end = note.left - left;
      root
        .querySelector("path")!
        .setAttribute(
          "d",
          end > x
            ? "M" + x + " " + y + " v7 H" + end
            : "M" + x + " " + y + " V" + (note.top - top),
        );
    };
    const observer = new ResizeObserver(draw);
    observer.observe(root);
    return () => observer.disconnect();
  }, []);
  return (
    <article className="excerpt" data-over={over}>
      <div className="folio">
        SaaS Agreement <span>§ 2.1</span>
      </div>
      <h2>2. Payment terms</h2>
      <div className="annotated" ref={annotation}>
        <svg aria-hidden="true">
          <path />
        </svg>
        <blockquote>
          <sup>2.1</sup>
          {before}
          <span className="term">
            <mark>45 days</mark>
            {after}
          </span>
        </blockquote>
        <div className="margin" aria-live="polite">
          Payment terms
          <strong>
            {over ? 45 - limit + " days over policy" : statuses[f.status]}
          </strong>
        </div>
      </div>
      <p>§ 8.1 &nbsp; The first invoice alone is due within 15 days.</p>
      <div className="threshold">
        Payment limit
        <div>
          {[30, 45, 60].map((n) => (
            <button
              key={n}
              disabled={busy}
              aria-pressed={limit === n}
              onClick={() => change(n)}
            >
              {n} days
            </button>
          ))}
        </div>
      </div>
    </article>
  );
}
