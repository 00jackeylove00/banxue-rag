import {defineConfig} from 'vite'
import vue from '@vitejs/plugin-vue'
import fs from 'node:fs'
const inline = {
 name:'single-portable-file',
 enforce:'post',
 transformIndexHtml(html,ctx){
   if(!ctx.bundle)return html
   const entry=Object.values(ctx.bundle).find(x=>x.isEntry)
   const styles=Object.values(ctx.bundle).filter(x=>x.fileName.endsWith('.css')).map(x=>x.source).join('\n')
   const license=fs.readFileSync('node_modules/vue/LICENSE','utf8')
   return html.replace(/<script[^>]*src=[^>]*><\/script>/g,'')
    .replace(/<link[^>]*stylesheet[^>]*>/g,'')
    .replace('</head>',()=>'<style>'+styles+'</style></head>')
    .replace('</body>',()=>'<script>/* Vue.js\n'+license+'*/\n'+entry.code.replaceAll('</script','<\\/script')+'</script></body>')
 }
}
export default defineConfig({plugins:[vue(),inline],build:{modulePreload:false,target:'es2020',cssCodeSplit:false}})
