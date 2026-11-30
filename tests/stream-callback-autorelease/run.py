#!/usr/bin/env python3
"""Production stream callbacks must not keep autoreleased objects on common-c threads."""
import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('--source-ref', help='read production code from this Git revision')
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
path = 'Limelight/Stream/Connection.m'
source = (subprocess.check_output(['git', 'show', f'{args.source_ref}:{path}'], cwd=root, text=True)
          if args.source_ref else (root / path).read_text())

def function(marker):
    start = source.index(marker)
    i = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[i] == '{') - (source[i] == '}')
        i += 1
    return source[start:i]

# Every callback moonlight-common-c invokes repeatedly during a stream.
per_event = ['int DrSubmitDecodeUnit(', 'void ArDecodeAndPlaySample(', 'void ClSetHdrMode(',
             'void ClLogMessage(', 'void ClRumble(', 'void ClRumbleTriggers(', 'void ClSetControllerLED(',
             'void ClSetAdaptiveTriggers(', 'void ClDs5HapticsIrV2(', 'void ClDs5HapticsPcm(',
             'void ClSetMotionEventState(', 'void ClConnectionStatusUpdate(', 'void ClClipboardItemReceived(',
             'void ClResolutionChanged(', 'void ClRemoteTextContext(', 'void ClClipboardDataReceived(']
unpooled = [m.split('(')[0].split()[-1] for m in per_event if '@autoreleasepool' not in function(m)]
if unpooled:
    print('Callbacks without an autorelease pool: ' + ', '.join(unpooled), file=sys.stderr)

declarations = '\n'.join(re.findall(r'^static .*\bgConnectionMap(?:Queue|QueueKey|Lock)?\b.*;$', source, re.M))
code = '\n\n'.join([declarations] + [function(m) for m in [
    'static void EnsureConnectionMap(', 'static void RegisterConnection(', 'static void UnregisterConnection(',
    'static Connection* ConnectionForContext(', 'static Connection* CurrentConnection(',
    'static VideoDecoderRenderer* ConnectionGetRendererSnapshot(',
    'static id<ConnectionCallbacks> ConnectionGetCallbacksSnapshot(',
    'int DrSubmitDecodeUnit(', 'void ClConnectionStatusUpdate(', 'void ClLogMessage(']])
fixture = Path(__file__).with_name('fixture.m').read_text().replace('// PRODUCTION_CODE', code)
with tempfile.TemporaryDirectory(prefix='moonlight-callback-autorelease-') as temp:
    src = Path(temp) / 'fixture.m'
    exe = Path(temp) / 'fixture'
    src.write_text(fixture)
    subprocess.run(['xcrun', 'clang', '-fobjc-arc', '-fblocks', '-Werror', '-Wno-unused-function',
                    '-framework', 'Foundation', *shlex.split(os.environ.get('EXTRA_CFLAGS', '')),
                    str(src), '-o', str(exe)], check=True)
    result = subprocess.run([str(exe)])
sys.exit(1 if unpooled or result.returncode else 0)
