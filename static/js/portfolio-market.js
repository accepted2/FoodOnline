(function(){
 const query=document.getElementById('fo-menu-query');
 if(query)query.addEventListener('input',()=>{let count=0;document.querySelectorAll('.fo-dish').forEach(el=>{el.hidden=!el.dataset.dish.toLowerCase().includes(query.value.toLowerCase().trim());if(!el.hidden)count++});document.querySelectorAll('.fo-menu-group').forEach(el=>{el.hidden=!el.querySelector('.fo-dish:not([hidden])')&&!!query.value});document.getElementById('fo-menu-empty').hidden=!!count});
 const toast=document.createElement('div');toast.className='fo-toast';toast.setAttribute('role','status');toast.hidden=true;document.body.append(toast);let timer;
 function note(text){toast.textContent=text;toast.hidden=false;clearTimeout(timer);timer=setTimeout(()=>toast.hidden=true,2800)}
 document.addEventListener('click',async e=>{const b=e.target.closest('[data-fo-action]');if(!b||b.disabled)return;e.preventDefault();const url=b.dataset.url,csrf=document.querySelector('#fo-csrf input')?.value;if(!csrf)return;const group=b.closest('.fo-qty')||b.closest('.fo-cart-row')||b;const controls=group.querySelectorAll('button');b.disabled=true;controls.forEach(x=>x.disabled=true);
 try{const r=await fetch(url,{method:'POST',credentials:'same-origin',headers:{'X-CSRFToken':csrf,'X-Requested-With':'XMLHttpRequest'}});const data=await r.json();if(data.status==='login_required'){note('Sign in to add dishes');location.assign('/login/');return}if(!r.ok||data.status!=='Success')throw Error(data.message||'Unable to update basket');
 const count=data.cart_counter.cart_count,counter=document.getElementById('cart_counter');if(counter)counter.textContent=count;
 const qty=document.getElementById('qty-'+b.dataset.food);if(qty&&data.qty!==undefined){qty.textContent=data.qty;qty.animate([{transform:'scale(1.16)'},{transform:'scale(1)'}],{duration:180})}
 if(b.dataset.row&&(b.dataset.foAction==='delete'||data.qty===0))document.getElementById('cart-item-'+b.dataset.row)?.remove();
 const amounts=data.cart_amount;for(const [id,value] of [['subtotal',amounts.subtotal],['total',amounts.grand_total]]){const el=document.getElementById(id);if(el)el.textContent=Number(value).toFixed(2)}
 Object.entries(amounts.tax_dict||{}).forEach(([key,rates])=>{const el=document.getElementById('tax-'+key);if(el)el.textContent=Number(Object.values(rates)[0]).toFixed(2)});
 if(!count){const empty=document.getElementById('empty-cart');if(empty)empty.hidden=false;const checkout=document.getElementById('fo-checkout');if(checkout)checkout.hidden=true;}
 note(b.dataset.foAction==='add'?'Added to basket':'Basket updated');
 }catch(err){note(err.message||'Could not update basket')}finally{b.disabled=false;controls.forEach(x=>x.disabled=false)}});
})();