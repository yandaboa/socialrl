#!/bin/bash
# rebuild the public standalone copy of infra_diagrams.html (served at /transcripts/s3_infra.html via Tailscale Funnel)
S=~/socialrl/sync_comm/verl_s3/infra_diagrams.html; D=~/socialrl/www_transcripts/transcripts/s3_infra.html
{ printf '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<style>*,*::before,*::after{box-sizing:border-box}body{margin:0}img{max-width:100%%}[hidden]{display:none!important}</style>\n'
  sed -n '1,/^<\/style>/p' $S; printf '</head>\n<body>\n'; sed -n '/^<\/style>/,$p' $S | tail -n +2; printf '</body>\n</html>\n'; } > $D.tmp && mv $D.tmp $D
curl -s -o /dev/null -w "public %{http_code} %{size_download} bytes\n" https://tyler-ms-7d86.tailf84859.ts.net/transcripts/s3_infra.html
