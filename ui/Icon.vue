<script setup>
defineProps({name:String})
const paths={
 download:'M12 3v12m-5-5 5 5 5-5M3 16v5h18v-5',
 play:'M6 4v16l13-8z',check:'M4 12l5 5L20 6',
 back:'M20 12H4m7-7-7 7 7 7',right:'m9 5 7 7-7 7',
 stack:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
 chat:'M21 11a8.5 8.5 0 0 1-8.5 8.5H4l1.4-4A8.5 8.5 0 1 1 21 11M8 10h8m-8 4h4',
 books:'M4 4v16M8 4v16M13 5l3-1 5 15-3 1z',
 chart:'M4 4v16h17M9 15v-5m5 5V4m5 11V8',
 plus:'M12 5v14M5 12h14',arrow:'M12 20V4m-7 7 7-7 7 7',
 go:'M5 19 19 5M7 5h12v12', loop:'M4 10a8 8 0 0 1 14-4l2 3m0-5v5h-5M20 14a8 8 0 0 1-14 4l-2-3m0 5v-5h5',
 book:'M12 6C9 4 6 4 2 4v15c4-1 7-1 10 1 3-2 6-2 10-1V4c-4 0-7 0-10 2v14',
 find:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0m-2 6 5 5',
 close:'m6 6 12 12M6 18 18 6',menu:'M3 6h18M3 12h18M3 18h18',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2',
 code:'m7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
 db:'M4 6c0-5 16-5 16 0s-16 5-16 0v12c0 5 16 5 16 0V6M4 12c0 5 16 5 16 0',
 cup:'M3 9h14v5c0 8-14 8-14 0V9m14 1h1c6 0 3 7-1 6M7 6V3m5 3V3M3 21h15',
 spark:'m10 3 2.4 7.6L20 13l-7.6 2.4L10 23l-2.4-7.6L0 13l7.6-2.4L10 3M19 1v6m-3-3h6',
 down:'m7 10 5 5 5-5',trash:'M4 6h16m-14 0 1 15h10l1-15m-9 0V3h6v3m-5 4v7m4-7v7',
 upload:'M3 15v5h18v-5m-9 0V3m-5 5 5-5 5 5',copy:'M9 9h12v12H9zM5 15H3V3h12v2'
}
</script>
<template><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="paths[name]"/></svg></template>
