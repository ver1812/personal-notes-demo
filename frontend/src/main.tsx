import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, useLocation } from "react-router";
import "./style.css";

const views = [
  ["notes", "All notes", "01"],
  ["folders", "Folders", "02"],
  ["trash", "Trash", "03"],
  ["settings", "Settings", "04"],
];

function App() {
  const location = useLocation();
  const view =
    views.find(([key]) => location.pathname === `/workspace/${key}`)?.[1] ??
    "All notes";
  return (
    <div className="app">
      <header className="topbar">
        <a className="brand" href="/workspace/notes">
          <span className="mark">n.</span>Personal Notes
        </a>
        <span className="build-label">
          LOCAL PREVIEW <span className="dot" />
        </span>
      </header>
      <aside className="sidebar">
        <p className="eyebrow">YOUR WORKSPACE</p>
        <nav aria-label="Workspace">
          {views.map(([key, label, num]) => (
            <NavLink key={key} to={`/workspace/${key}`}>
              <span>{label}</span>
              <span className="nav-number">{num}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className="small-mark">n.</span>
          <p>
            A little space
            <br />
            for your thoughts.
          </p>
        </div>
      </aside>
      <main>
        <div className="heading">
          <div>
            <p className="eyebrow">PERSONAL NOTES / WORKSPACE</p>
            <h1>{view}</h1>
          </div>
          <span className="preview-badge">Shell preview</span>
        </div>
        <div className="notice">
          <span className="notice-icon" aria-hidden="true">
            i
          </span>
          <p>
            <strong>A first look at your workspace.</strong> This is a layout
            preview. Accounts, notes and saving arrive in later increments.
          </p>
        </div>
        <label className="mobile-selector">
          Workspace view
          <select
            value={location.pathname}
            onChange={(e) => {
              window.location.href = e.target.value;
            }}
          >
            {views.map(([key, label]) => (
              <option key={key} value={`/workspace/${key}`}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <div className="workspace-grid">
          <section className="note-list" aria-labelledby="list-heading">
            <div className="list-heading">
              <h2 id="list-heading">Your notes</h2>
              <span className="count">0</span>
            </div>
            <label className="search-label">
              Search notes
              <input
                disabled
                placeholder="Search is coming soon"
                type="search"
              />
            </label>
            <button className="new-note" disabled>
              + New note <span>Coming soon</span>
            </button>
            <div className="list-empty">
              <div className="paper-icon" aria-hidden="true">
                ≡
              </div>
              <h3>Room for your ideas</h3>
              <p>
                Your notes will appear here.
                <br />
                Nothing has been created yet.
              </p>
            </div>
            <div className="list-footer">NOTE LIST PLACEHOLDER</div>
          </section>
          <section className="editor" aria-labelledby="editor-heading">
            <div className="editor-top">
              <span>EDITOR PREVIEW</span>
              <span className="not-connected">Not connected</span>
            </div>
            <div className="editor-empty">
              <div className="large-paper" aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <p className="eyebrow">A CLEAR PAGE, A CLEAR MIND</p>
              <h2 id="editor-heading">
                Good things start
                <br />
                with a small note.
              </h2>
              <p>
                A place to collect ideas, find a thought,
                <br className="desktop-break" /> and pick up where you left off.
              </p>
              <div className="placeholder-tag">
                Writing & saving coming soon
              </div>
            </div>
            <div className="editor-footer">
              <span>Workspace shell · Increment 1A</span>
              <span>No data is saved</span>
            </div>
          </section>
        </div>
        <footer className="page-footer">
          Built with care. Ready for what comes next.
          <span>Sample data only · Portfolio project</span>
        </footer>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
