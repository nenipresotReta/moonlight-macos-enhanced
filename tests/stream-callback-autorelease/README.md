# Stream callback autorelease regression

Run on macOS with the Xcode command-line tools:

```sh
python3 tests/stream-callback-autorelease/run.py
python3 tests/stream-callback-autorelease/run.py --source-ref testing
```

moonlight-common-c calls the video, audio and connection callbacks on pthreads
it creates itself. Nothing drains an autorelease pool on those threads until
they exit at the end of the stream, so every autoreleased object a callback
creates stays alive for the whole stream.

The fixture compiles the production connection map, `CurrentConnection`,
`DrSubmitDecodeUnit`, `ClConnectionStatusUpdate` and `ClLogMessage` against a
renderer and callbacks that autorelease objects, as the production ones do. It
calls each callback 100000 times on a plain pthread and measures heap growth
before the thread exits. It does not open a stream, decode video or play audio.

Coverage:

- The connection lookup does not allocate a key per call.
- Video frames, connection status updates and common-c log lines release their
  autoreleased objects within the callback.
- Registration, lookup and unregistration return the right connection, and the
  map releases a connection once it is unregistered.
- Every per-frame, per-packet and per-event callback body has an autorelease
  pool. `ArDecodeAndPlaySample` and the controller, clipboard, HDR, resolution
  and text-context callbacks are checked this way only.

Callbacks that run once per stream (setup, start, stop, stage and termination)
are not covered: whatever they autorelease is bounded and released when the
thread exits.

The previous revision grows by about 4 MB per 100000 calls in each case.
