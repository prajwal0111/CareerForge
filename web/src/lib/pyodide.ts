/**
 * Lazy-loaded in-browser Python execution powered by Pyodide (WebAssembly).
 *
 * Security invariant: student code runs exclusively inside the user's own
 * browser WebAssembly runtime — never on the CareerForge API host.
 */

const PYODIDE_CDN = "https://cdn.jsdelivr.net/pyodide/v0.27.3/full/";

interface PyodideInstance {
  runPythonAsync: (code: string) => Promise<unknown>;
  setStdout: (options: { batched: (line: string) => void }) => void;
  setStderr: (options: { batched: (line: string) => void }) => void;
}

declare global {
  interface Window {
    loadPyodide?: (config: { indexURL: string }) => Promise<PyodideInstance>;
  }
}

let pyodidePromise: Promise<PyodideInstance> | null = null;

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${src}"]`);
    if (existing) {
      if (window.loadPyodide) {
        resolve();
        return;
      }
      existing.addEventListener("load", () => resolve(), { once: true });
      existing.addEventListener("error", () => reject(new Error("Failed to load Pyodide runtime.")), { once: true });
      return;
    }
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.crossOrigin = "anonymous";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load Pyodide runtime from CDN."));
    document.head.appendChild(script);
  });
}

async function getPyodide(): Promise<PyodideInstance> {
  if (!pyodidePromise) {
    pyodidePromise = (async () => {
      await loadScript(`${PYODIDE_CDN}pyodide.js`);
      if (!window.loadPyodide) {
        throw new Error("Pyodide loader did not initialize.");
      }
      return window.loadPyodide({ indexURL: PYODIDE_CDN });
    })().catch((err) => {
      pyodidePromise = null;
      throw err;
    });
  }
  return pyodidePromise;
}

export interface BrowserRunResult {
  stdout: string;
  stderr: string;
  runtimeMs: number;
}

export async function runPythonInBrowser(code: string): Promise<BrowserRunResult> {
  const py = await getPyodide();
  const outLines: string[] = [];
  const errLines: string[] = [];

  py.setStdout({ batched: (line) => outLines.push(line) });
  py.setStderr({ batched: (line) => errLines.push(line) });

  const started = performance.now();
  try {
    await py.runPythonAsync(code);
  } catch (err) {
    errLines.push(err instanceof Error ? err.message : String(err));
  }
  const runtimeMs = Math.round(performance.now() - started);

  return {
    stdout: outLines.join("\n").trim(),
    stderr: errLines.join("\n").trim(),
    runtimeMs,
  };
}
