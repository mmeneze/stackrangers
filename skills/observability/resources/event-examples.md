# Event helper sketches

Minimal helpers that write one JSON line per event to stdout. Swap the body for your sink
(database insert, Sentry, OpenTelemetry) without changing the call sites.

## JavaScript (ESM)

```js
// shared/logEvent.js
const SENSITIVE = /token|secret|password|authorization|api[_-]?key|cookie/i;

function sanitize(obj = {}) {
  return Object.fromEntries(
    Object.entries(obj).map(([k, v]) => [k, SENSITIVE.test(k) ? '[redacted]' : v]),
  );
}

/**
 * @param {{event: string, level: 'error'|'warn'|'info', errorClass?: 'expected'|'unexpected',
 *          errorCode?: string, message: string, correlationId: string,
 *          context?: object, error?: Error}} e
 */
export function logEvent(e) {
  const line = {
    ts: new Date().toISOString(),
    event: e.event,
    level: e.level,
    error_class: e.errorClass,
    error_code: e.errorCode,
    message: e.message,
    correlation_id: e.correlationId,
    context: sanitize(e.context),
    ...(e.errorClass === 'unexpected' && e.error ? { stack: e.error.stack } : {}),
  };
  process.stdout.write(JSON.stringify(line) + '\n');
}
```

Call site at a boundary:

```js
try {
  invoice = await parseInvoice(file);
} catch (err) {
  logEvent({
    event: 'billing.invoice_parse.failed', level: 'error', errorClass: 'unexpected',
    errorCode: 'PARSE_ERROR', message: 'invoice parse failed',
    correlationId: req.id, context: { invoiceId: file.id, sizeBytes: file.size }, error: err,
  });
  throw new Error('invoice parse failed', { cause: err });
}
```

## Python

```python
# shared/log_event.py
import json, re, sys, traceback
from datetime import datetime, timezone

_SENSITIVE = re.compile(r"token|secret|password|authorization|api[_-]?key|cookie", re.I)

def log_event(event, level, message, correlation_id, *, error_class=None,
              error_code=None, context=None, error=None):
    ctx = {k: ("[redacted]" if _SENSITIVE.search(k) else v) for k, v in (context or {}).items()}
    line = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event, "level": level, "error_class": error_class,
        "error_code": error_code, "message": message,
        "correlation_id": correlation_id, "context": ctx,
    }
    if error_class == "unexpected" and error is not None:
        line["stack"] = "".join(traceback.format_exception(error))
    sys.stdout.write(json.dumps(line) + "\n")
```

## A test that proves the event

```js
test('invoice parse failure emits billing.invoice_parse.failed', async () => {
  const lines = captureStdout();
  await assert.rejects(handler(badRequest));
  const ev = lines.map(JSON.parse).find((l) => l.event === 'billing.invoice_parse.failed');
  assert.equal(ev.level, 'error');
  assert.ok(ev.correlation_id);
});
```
