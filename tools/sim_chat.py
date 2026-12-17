#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""브라우저 없이 app.js의 로드·변론 도우미 경로를 실제로 돌려 본다(quickjs + 최소 DOM 스텁)."""
import json
import os
import sys

import quickjs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


STUB = r"""
var __log = [];
function El(id){
  this.id = id; this.innerHTML=''; this.textContent=''; this.value=''; this.hidden=false;
  this.dataset={}; this.style={}; this.children=[]; this.scrollTop=0; this.offsetTop=0;
  this.clientHeight=200; this.firstElementChild=null;
  this.classList={add:function(){},remove:function(){},toggle:function(){},contains:function(){return false;}};
}
El.prototype.addEventListener=function(){};
El.prototype.appendChild=function(c){ this.children.push(c); };
El.prototype.remove=function(){ this.removed=true; };
El.prototype.focus=function(){};
El.prototype.querySelector=function(){ return new El('sub'); };
El.prototype.querySelectorAll=function(){ return []; };
El.prototype.closest=function(){ return null; };
var __els = {};
var document = {
  querySelector: function(s){ return __els[s] || (__els[s]=new El(s)); },
  querySelectorAll: function(){ return []; },
  getElementById: function(s){ return __els['#'+s] || (__els['#'+s]=new El(s)); },
  createElement: function(){ var e=new El('tmp'); e.firstElementChild=null;
     Object.defineProperty(e,'firstElementChild',{get:function(){return new El('child');}}); return e; },
  addEventListener: function(){},
  body: { style: {}, scrollHeight: 1000 }
};
document.createElement = function(){
  var e = new El('tmp');
  Object.defineProperty(e, 'firstElementChild', { get: function(){ var c=new El('child'); c.innerHTML=e.innerHTML; return c; } });
  return e;
};
var window = { addEventListener: function(){}, scrollTo: function(){}, location:{search:''} };
var navigator = {};
var location = { search: '' };
function setTimeout(fn, ms){ Promise.resolve().then(fn); return 0; }
function URLSearchParams(s){ this.s=s; }
URLSearchParams.prototype.get=function(){ return null; };
"""


def main():
    app = read("app.js")
    ctx = quickjs.Context()
    ctx.eval(STUB)

    def fetch_stub(url):
        u = str(url).split("?")[0]
        try:
            body = read(u)
        except Exception:
            return json.dumps({"ok": False, "status": 404})
        return body

    ctx.add_callable("__read", fetch_stub)
    fetch_js = "__read"
    ctx.eval("""
      function fetch(url){
        return Promise.resolve({ ok:true, status:200, json:function(){ return Promise.resolve(JSON.parse(__read(String(url)))); } });
      }
    """)

    ctx.eval(app)
    ctx.eval("var __ready = load().then(function(){ __log.push('loaded'); }).catch(function(e){ __log.push('load error: '+e); });")
    for _ in range(200):
        if ctx.execute_pending_job() is None:
            pass
    ctx.eval("var __mt = renderMeta();")
    for _ in range(200):
        ctx.execute_pending_job()
    print("count:", ctx.eval("document.querySelector('#count').innerHTML"))
    print("meta:", ctx.eval("document.querySelector('#sitMeta').textContent"))
    print("log:", ctx.eval("JSON.stringify(__log)"))

    queries = ["차용증 없이 돈을 빌려줬는데 갚지 않아요", "윗집 누수로 천장이 젖었어요",
               "회사에서 갑자기 해고했어요", "보험금 청구했는데 거절당했어요",
               "카페에 악플이 올라왔어요", "일하다 다쳤는데 산재 되나요"]
    for q in queries:
        # 매 질문마다 채팅 로그를 비우고 pushMsg 결과 확인
        ctx.eval("document.querySelector('#chatlog').children=[];")
        ctx.eval("var __q = ask(%s);" % json.dumps(q, ensure_ascii=False))
        for _ in range(400):
            ctx.execute_pending_job()
        n = ctx.eval("document.querySelector('#chatlog').children.length")
        heads = ctx.eval("JSON.stringify(document.querySelector('#chatlog').children.map(function(c){return c.innerHTML.slice(0,120)}))")
        print("\n▶", q, "| messages:", n)
        if os.environ.get("FULL"):
            full = ctx.eval("JSON.stringify(document.querySelector('#chatlog').children.filter(function(c){return (c.innerHTML||'').indexOf('typing')<0}).map(function(c){return c.innerHTML.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ') }))")
            for h in json.loads(full):
                print("   -", h[:700])
        else:
            for h in json.loads(heads):
                print("   ", h.replace("\n", " ")[:110])


if __name__ == "__main__":
    sys.exit(main())
