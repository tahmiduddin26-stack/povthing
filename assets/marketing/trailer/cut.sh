#!/bin/sh
# cut.sh: take:start:seconds for each shot, in order
set -e
i=0; : > list.txt
for s in take2:25:2.4 take3:23.5:3 take3:28.5:2.4 take1:222:2.4 take3:50:2.4 take1:14.6:2 take2:90:2.2 take3:101:2.4 take3:143:3; do
  i=$((i+1)); IFS=:; set -- $s; unset IFS
  ffmpeg -v error -y -ss $2 -t $3 -i $1.mkv -an -vf "crop=1584:891:175:196,scale=1920:1080:flags=lanczos,fps=60" -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p clip$i.mp4
  echo "file clip$i.mp4" >> list.txt
done
ffmpeg -v error -y -f concat -safe 0 -i list.txt -c copy -movflags +faststart trailer_v1.mp4
rm clip*.mp4 list.txt
