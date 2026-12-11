"""Build a standalone Xmatrix listening player from a UTF-8 text file (stdlib only)."""
import argparse
import json
import re
from pathlib import Path


PAGE = r'''<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Xmatrix · 听与讲</title>
<style>
:root{font-family:system-ui,sans-serif;color:#18302e;background:#f5f3ec;line-height:1.6}
body{max-width:850px;margin:32px auto;padding:0 20px 40px}h1{margin-bottom:0}p{margin:.6em 0}
.controls{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:20px 0}
button,select,input{font:inherit}button,select{padding:8px 13px;border:1px solid #708780;border-radius:6px;background:white;color:inherit}
button{cursor:pointer}button:disabled{opacity:.5;cursor:not-allowed}button:hover:not(:disabled){background:#e2ece5}
label{display:inline-flex;gap:7px;align-items:center;flex-wrap:wrap}#voice{max-width:100%}
#status{min-height:1.6em;background:#e5eae2;padding:10px;border-radius:6px}
#sentences{padding-left:2em}#sentences button{text-align:left;border:0;background:transparent;width:100%;padding:9px}
#sentences button[aria-current="true"]{background:#dce9db;outline:2px solid #42715f}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}audio{width:100%;margin-top:12px}
.note{font-size:.92rem;color:#4c605c}input[type="number"]{width:4em}input[type="range"]{width:140px}
</style>
<h1 id="heading">Xmatrix · 听与讲</h1>
<p id="language"></p>
<p class="note">浏览器朗读依赖已安装或浏览器提供的目标语言语音；部分语音服务可能联网处理文本。不会自动改用其他语种。播放器本身不加载外部资源。若没有可用语音，可导入已有音频反复听。</p>
<div class="controls">
  <label>语音 <select id="voice" aria-label="目标语言语音"></select></label>
  <label>语速 <input id="rate" type="range" min="0.5" max="1.5" step="0.05" value="1"><output id="rateValue">1.00×</output></label>
  <label>句间停顿 <input id="gap" type="number" min="0" max="20" step="0.5" value="1">秒</label>
  <label>循环 <select id="repeat"><option value="off">不循环</option><option value="sentence">当前句循环</option><option value="all">全文循环</option></select></label>
</div>
<div class="controls">
  <button id="previous">上一句</button><button id="play">播放 / 从当前句开始</button><button id="stop">停止</button><button id="next">下一句</button>
</div>
<p id="status" role="status" aria-live="polite"></p>
<ol id="sentences"></ol>
<details><summary>查看完整纯文本</summary><pre id="transcript"></pre></details>
<details><summary>导入已有 WAV / MP3 音频</summary>
  <p class="note">浏览器读取你选择的本地文件；不会由本播放器上传。音频文件循环独立于上方的朗读句子循环。</p>
  <label>本地音频 <input id="audioFile" type="file" accept="audio/*,.wav,.mp3"></label>
  <label><input id="audioLoop" type="checkbox">循环播放音频文件</label>
  <audio id="recording" controls preload="metadata"></audio>
</details>
<script id="lesson-data" type="application/json">__XMATRIX_DATA__</script>
<script>
'use strict';
const data = JSON.parse(document.getElementById('lesson-data').textContent);
const $ = id => document.getElementById(id);
const synth = window.speechSynthesis;
const base = lang => lang.toLowerCase().replace(/_/g,'-').split('-')[0];
let sentences;
try { sentences = Array.from(new Intl.Segmenter(data.lang,{granularity:'sentence'}).segment(data.text), x=>x.segment.trim()).filter(Boolean); }
catch { sentences = (data.text.match(/[^.!?。！？]+(?:[.!?。！？]+|$)/gu)||[data.text]).map(x=>x.trim()).filter(Boolean); }
let current=0, epoch=0, timer=null, playing=false, activeUtterance=null, audioURL=null;
$('heading').textContent=data.title;
document.title=data.title+' · Xmatrix';
$('language').textContent='目标语言：'+data.lang+' · 点击任意句子，再点播放';
$('transcript').textContent=data.text;
const buttons=sentences.map((sentence,index)=>{
  const item=document.createElement('li'), button=document.createElement('button');
  button.textContent=sentence;
  button.onclick=()=>{stop();current=index;highlight();status('已选择第 '+(current+1)+' 句。');};
  item.append(button);$('sentences').append(item);return button;
});
function status(message){$('status').textContent=message;}
function highlight(){buttons.forEach((b,i)=>b.setAttribute('aria-current',String(i===current)));}
function voices(){
  if(!synth)return [];
  return synth.getVoices().filter(v=>base(v.lang)===base(data.lang)).sort((a,b)=>
    Number(b.lang.toLowerCase()===data.lang.toLowerCase())-Number(a.lang.toLowerCase()===data.lang.toLowerCase()));
}
function refreshVoices(){
  const selected=$('voice').value, available=voices();$('voice').replaceChildren();
  for(const v of available){const option=document.createElement('option');option.value=v.voiceURI;option.textContent=v.name+' · '+v.lang+(v.localService?' · 本地':' · 服务可能联网');$('voice').append(option);}
  if(available.some(v=>v.voiceURI===selected))$('voice').value=selected;
  if(!available.length){const option=document.createElement('option');option.textContent='没有匹配语音';option.value='';$('voice').append(option);}
  if(!playing)status(available.length?'已就绪；播放需要点击按钮。':'没有 '+data.lang+' 语音。请检查系统语音，或导入已有音频。');
}
function stop(message){
  epoch++;playing=false;clearTimeout(timer);timer=null;
  if(synth)synth.cancel();activeUtterance=null;
  if(message!==false)status(typeof message==='string'?message:'已停止。');
}
function speak(token){
  if(!playing||token!==epoch)return;
  const available=voices(), chosen=available.find(v=>v.voiceURI===$('voice').value)||available[0];
  if(!chosen){stop('没有匹配的 '+data.lang+' 语音，无法朗读。可导入已有音频。');return;}
  highlight();
  const utterance=new SpeechSynthesisUtterance(sentences[current]);activeUtterance=utterance;
  utterance.voice=chosen;utterance.lang=data.lang;utterance.rate=Number($('rate').value);
  status('朗读第 '+(current+1)+' / '+sentences.length+' 句。');
  utterance.onerror=event=>{if(token===epoch)stop('朗读失败：'+event.error+'。请换语音，或导入已有音频。');};
  utterance.onend=()=>{
    if(!playing||token!==epoch)return;
    const mode=$('repeat').value;
    let next=current+(mode==='sentence'?0:1);
    if(next>=sentences.length){if(mode==='all')next=0;else {stop('本轮朗读完成。');return;}}
    const gap=Math.min(20,Math.max(0,Number($('gap').value)||0))*1000;
    status('停顿跟读中…');
    timer=setTimeout(()=>{if(playing&&token===epoch){current=next;speak(token);}},gap);
  };
  synth.speak(utterance);
}
$('play').onclick=()=>{stop(false);$('recording').pause();refreshVoices();playing=true;speak(epoch);};
$('stop').onclick=()=>{stop();$('recording').pause();};
function move(delta){stop(false);current=Math.max(0,Math.min(sentences.length-1,current+delta));highlight();status('已选择第 '+(current+1)+' 句。');}
$('previous').onclick=()=>move(-1);$('next').onclick=()=>move(1);
$('voice').onchange=()=>stop('语音已变更；点击播放继续。');
$('rate').oninput=()=>{$('rateValue').textContent=Number($('rate').value).toFixed(2)+'×';};
$('audioFile').onchange=()=>{
  const file=$('audioFile').files[0];if(!file)return;
  stop('音频已导入；请用下方音频控件播放。');
  if(audioURL)URL.revokeObjectURL(audioURL);
  audioURL=URL.createObjectURL(file);$('recording').src=audioURL;
};
$('audioLoop').onchange=()=>{$('recording').loop=$('audioLoop').checked;};
$('recording').onplay=()=>stop('正在播放导入的音频。');
window.addEventListener('pagehide',()=>{stop(false);if(audioURL)URL.revokeObjectURL(audioURL);});
highlight();refreshVoices();
if(synth)synth.addEventListener('voiceschanged',refreshVoices);
else {$('play').disabled=true;status('浏览器没有朗读接口。可导入已有音频。');}
</script>
</html>
'''


def build_player(text, lang, title="Xmatrix · 听与讲"):
    if not text.strip():
        raise ValueError("Transcript is empty.")
    if not re.fullmatch(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*", lang):
        raise ValueError("Use a BCP-47 language tag, such as en-US, ja-JP or es-ES.")
    # ASCII JSON plus escaped '<' keeps even '</script>' inert inside a data script.
    payload = json.dumps({"text": text, "lang": lang, "title": title}, ensure_ascii=True).replace("<", r"\u003c")
    return PAGE.replace("__XMATRIX_DATA__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?", help="UTF-8 plain transcript (without Markdown stage directions)")
    parser.add_argument("--input", dest="input_option", type=Path, help="Alternative to the positional input path")
    parser.add_argument("--lang", required=True, help="BCP-47 target language, e.g. en-US / ja-JP / es-ES")
    parser.add_argument("--output", type=Path, required=True, help="Standalone .html player")
    parser.add_argument("--title", default="Xmatrix · 听与讲")
    args = parser.parse_args()
    try:
        if bool(args.input) == bool(args.input_option):
            raise ValueError("Supply exactly one input path, either positional or --input.")
        source = args.input or args.input_option
        if source.resolve() == args.output.resolve():
            raise ValueError("Input and output must be different files.")
        page = build_player(source.read_text(encoding="utf-8-sig"), args.lang, args.title)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(page, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
