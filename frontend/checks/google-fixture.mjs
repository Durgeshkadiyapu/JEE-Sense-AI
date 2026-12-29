// Keep isolated browser checks offline, even on origins without a registered client.
export async function installGoogleFixture(page) {
  await page.route("https://accounts.google.com/gsi/client", (r) =>
    r.fulfill({
      contentType: "text/javascript",
      body: `
 window.google={accounts:{id:{
 initialize(config){this.options=config},
 renderButton(el,{width}){
 const b=document.createElement('button');b.style.width=width+'px';b.textContent='Continue with Google';b.type='button';
 b.onclick=()=>this.options.callback({credential:"fixture"});el.appendChild(b)
 }
 }}}`,
    }),
  );
}
