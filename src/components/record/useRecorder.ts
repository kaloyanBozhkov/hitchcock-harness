'use client';
// The recorder (recorder.ts) of the record page, and of a talk, with the browser behind it. What Safari needs, it needs here:
// - mp4 first: Safari records nothing else, and an iPhone plays it back everywhere;
// - no echo cancelling, noise suppression or automatic level: the studio cleans up lightly by itself;
// - the level meter's AudioContext is made in the tap, before the microphone is asked for, or it never runs;
// - the microphone is open for one recording only, so that playing goes to the loudspeaker.
import { useEffect, useState, useSyncExternalStore } from 'react';
import { createRecorder, type Keeping, type Mic, type Recorder, type RecorderState, type Running, type Take } from './recorder';

const TYPES: { mime: string; ext: 'm4a' | 'webm' }[] = [{ mime: 'audio/mp4', ext: 'm4a' }, { mime: 'audio/webm;codecs=opus', ext: 'webm' }, { mime: 'audio/webm', ext: 'webm' }];
const SOUND: MediaTrackConstraints = { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 };

const browser: Mic = {
  there: () => !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined',
  open: () => navigator.mediaDevices.getUserMedia({ audio: SOUND }),
  type: () => TYPES.find((t) => MediaRecorder.isTypeSupported(t.mime)),
  record: (stream, mimeType) => new MediaRecorder(stream, { mimeType, audioBitsPerSecond: 128_000 }),
  meter: () => {
    let ctx: AudioContext | undefined;
    let analyser: AnalyserNode | undefined;
    const samples = new Float32Array(2048);
    try { ctx = new AudioContext(); void ctx.resume().catch(() => undefined); } catch { /* no meter: the bar stays still */ }
    return {
      watch: (stream) => {
        if (!ctx) return;
        analyser = ctx.createAnalyser();
        analyser.fftSize = samples.length;
        ctx.createMediaStreamSource(stream).connect(analyser);
      },
      level: () => {
        if (!analyser || ctx?.state !== 'running') return undefined;
        analyser.getFloatTimeDomainData(samples);
        return Math.sqrt(samples.reduce((a, x) => a + x * x, 0) / samples.length);
      },
      wake: () => { void ctx?.resume().catch(() => undefined); },
      close: () => { void ctx?.close().catch(() => undefined); },
    };
  },
  awake: async () => navigator.wakeLock?.request('screen'),
  hidden: (cb) => {
    const look = () => { if (document.visibilityState === 'hidden') cb(); };
    document.addEventListener('visibilitychange', look);
    window.addEventListener('pagehide', cb);
    look();
    return () => { document.removeEventListener('visibilitychange', look); window.removeEventListener('pagehide', cb); };
  },
  now: () => performance.now(),
  sight: ({ see, left }) => {
    const look = () => see(document.visibilityState !== 'hidden');
    document.addEventListener('visibilitychange', look);
    window.addEventListener('pagehide', left);
    look();
    return () => { document.removeEventListener('visibilitychange', look); window.removeEventListener('pagehide', left); };
  },
  wall: () => Date.now(),
  by: () => {
    const ua = navigator.userAgent;
    const [, ios] = /OS (\d+[_\d]*) like Mac/.exec(ua) ?? [];
    const [, name, version] = /(CriOS|FxiOS|EdgiOS|Chrome|Firefox|Version)\/(\d+[.\d]*)/.exec(ua) ?? [];
    return `${name === 'CriOS' ? 'Chrome' : name === 'FxiOS' ? 'Firefox' : name === 'EdgiOS' ? 'Edge' : name === 'Version' ? 'Safari' : name ?? 'another browser'} ${version ?? ''}${ios ? ` on iOS ${ios.replaceAll('_', '.')}` : ''}`.trim();
  },
};

const IDLE: RecorderState = { phase: 'idle' };
const STILL: Running = { seconds: 0, level: 0 };

/** The page's one recorder; `onTake` and `keeping` are those of the first drawing. */
export function useRecorder(onTake: (t: Take) => void, keeping?: Keeping): { recorder: Recorder; state: RecorderState } {
  const [recorder] = useState(() => createRecorder(browser, onTake, keeping));
  const state = useSyncExternalStore(recorder.subscribe, recorder.get, () => IDLE);
  useEffect(() => () => recorder.leave(), [recorder]);
  return { recorder, state };
}
export const useRunning = (recorder: Recorder): Running => useSyncExternalStore(recorder.subscribe, recorder.running, () => STILL);

/** Whether this page may use the microphone, as far as the browser says before it is asked: `ask` where it does not say,
 *  `none` where there is nothing to ask (http, or an app's own browser). Undefined until the page runs. */
export function useMicBefore(): 'ask' | 'yes' | 'none' | undefined {
  const [before, set] = useState<'ask' | 'yes' | 'none'>();
  useEffect(() => {
    let live = true;
    const say = (x: 'ask' | 'yes' | 'none') => { if (live) set(x); };
    if (!browser.there()) say('none');
    else (navigator.permissions?.query({ name: 'microphone' as PermissionName }) ?? Promise.reject(new Error('it does not say'))).then((p) => say(p.state === 'granted' ? 'yes' : 'ask')).catch(() => say('ask'));
    return () => { live = false; };
  }, []);
  return before;
}
