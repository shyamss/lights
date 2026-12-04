import test from 'node:test';
import assert from 'node:assert/strict';
import {readText} from '../src/body.js';

test('streamed bodies stop at the limit even when Content-Length is too small', async () => {
  let canceled=false;
  const stream=new ReadableStream({
    start(controller) {
      controller.enqueue(new TextEncoder().encode('1234'));
      controller.enqueue(new TextEncoder().encode('5678'));
    },
    cancel() {canceled=true;},
  });
  const request=new Request('https://example.test',{method:'POST',headers:{'content-length':'1'},body:stream,duplex:'half'});
  await assert.rejects(readText(request,6),error=>error.status===413);
  assert.equal(canceled,true);
});

test('UTF-8 decoding survives boundaries inside a character', async () => {
  const bytes=new TextEncoder().encode('aé🙂');
  const stream=new ReadableStream({start(controller) {
    for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
    controller.close();
  }});
  assert.equal(await readText(new Request('https://example.test',{method:'POST',body:stream,duplex:'half'}),10),'aé🙂');
});
