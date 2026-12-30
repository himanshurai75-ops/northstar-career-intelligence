const fs=require('node:fs')
fs.mkdirSync('public/vendor',{recursive:true})
for(const [src,out] of Object.entries({'pdfjs-dist/build/pdf.min.mjs':'pdf.min.mjs','pdfjs-dist/build/pdf.worker.min.mjs':'pdf.worker.min.mjs','fflate/esm/browser.js':'fflate.mjs','pdfjs-dist/LICENSE':'pdf.LICENSE.txt','fflate/LICENSE':'fflate.LICENSE.txt'}))fs.copyFileSync('node_modules/'+src,'public/vendor/'+out)
