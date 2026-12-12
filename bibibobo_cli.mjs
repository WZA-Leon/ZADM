#!/usr/bin/env node
// ZADM 内部用：把一句话合成 bibibobo 小人声，输出 WAV。
// 用法：node bibibobo_cli.mjs "文本" 输出.wav [fish|lumo] [--step=0.13] [--volume=100]
import {writeFileSync} from 'node:fs';
import {synth, toWav} from './bibibobo.js';

const argv = process.argv.slice(2);
const opt = {};
const rest = [];
for (const arg of argv) {
  if (arg.startsWith('--')) {
    const [k, v] = arg.slice(2).split('=');
    opt[k] = v;
  } else {
    rest.push(arg);
  }
}
const [text, file = 'bibibobo.wav', voice = 'fish'] = rest;
if (!text) {
  console.error('用法：node bibibobo_cli.mjs "文本" 输出.wav [fish|lumo] [--step=0.13] [--volume=100]');
  process.exit(2);
}

const opts = {voice};
if (opt.step) opts.step = Number(opt.step);
const samples = synth(text, opts);

// 音量 0~100：先按比例缩放，再软限幅，避免削波破音
const volume = Math.max(0, Math.min(100, Number(opt.volume ?? 100))) / 100;
if (volume !== 1) {
  for (let i = 0; i < samples.length; i++) samples[i] = Math.tanh(samples[i] * volume);
}

writeFileSync(file, toWav(samples));
console.log(JSON.stringify({file, seconds: +(samples.length / 44100).toFixed(2)}));
