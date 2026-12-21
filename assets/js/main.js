(function(){
var $=function(s,r){return(r||document).querySelector(s)},$$=function(s,r){return[].slice.call((r||document).querySelectorAll(s))};
var sub=document.body.classList.contains('sub');
var sl=$$('.slide'),dots=$('.dots'),i=0,t;
if(sl.length){
sl.forEach(function(_,k){var b=document.createElement('button');b.setAttribute('aria-label','Slide '+(k+1));b.onclick=function(){go(k)};dots.appendChild(b)});
function go(n){i=(n+sl.length)%sl.length;sl.forEach(function(s,k){s.classList.toggle('on',k===i)});$$('button',dots).forEach(function(d,k){d.classList.toggle('on',k===i)});clearInterval(t);t=setInterval(function(){go(i+1)},6000)}
$('.prev').onclick=function(){go(i-1)};$('.next').onclick=function(){go(i+1)};go(0);
}
var h=$('#hdr'),top=$('#top'),all=$$('nav a');
var links=all.filter(function(a){return a.getAttribute('href').charAt(0)==='#'});
var secs=links.map(function(a){return $(a.getAttribute('href'))});
function onScroll(){var y=window.scrollY;h.classList.toggle('solid',sub||y>60);top.classList.toggle('show',y>400);
if(!sub){var cur=0;secs.forEach(function(s,k){if(s&&s.getBoundingClientRect().top<120)cur=k});links.forEach(function(a,k){a.classList.toggle('on',k===cur)})}}
window.addEventListener('scroll',onScroll,{passive:true});onScroll();
top.onclick=function(){window.scrollTo({top:0,behavior:'smooth'})};
$('#bg').onclick=function(){$('#nv').classList.toggle('open')};
all.forEach(function(a){a.addEventListener('click',function(){$('#nv').classList.remove('open')})});
function count(el){var n=+el.dataset.n,c=0,st=Math.max(1,Math.round(n/40));var iv=setInterval(function(){c=Math.min(n,c+st);el.textContent=c+'+';if(c>=n)clearInterval(iv)},30)}
var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');$$('[data-n]',e.target).forEach(count);io.unobserve(e.target)}})},{threshold:.1});
$$('.rv').forEach(function(e){io.observe(e)});
})();
