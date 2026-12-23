#!/bin/bash
# photograph every bowl from three places along the line; resumes where it stopped
#   BOWL_CACHE=<cache> PY=<python with bpy> source/bowls/shoot_all.sh <exr dir> [jobs]
cd "$(dirname "$0")"; out=$1; jobs=${2:-4}; PY=${PY:-python3}; mkdir -p "$out"
printf '%s\n' strawberry mango granola dates figs kiwi blueberries grapes honeydew pineapple gummies mms brownies rainbow chips krispies oreo cookies biscoffbits dough chunks worms sour coconut jimmies sprinkles pistachio nutella biscoff cinnamon raspberry |
  xargs -P "$jobs" -I{} sh -c "'$PY' shoot.py {} '$out' --az=-20,0,20 --w 800 --h 500 --spp ${SPP:-24} --threads 1 > '$out/{}.log' 2>&1"
