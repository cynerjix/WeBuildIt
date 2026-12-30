---
name: modular-map-kits
description: Use for towns, dungeons, cities, buildings with interiors. Build a modular kit, finish ONE complete slice first, let one hero piece set the style, check it at avatar scale, compare variants fairly. Based on YorusDevs.
---
# Modular map kits (YorusDevs workflow)

## Two passes
1. **Draft slice**: one complete piece of the map (a building with its interior, the street in front)
   using simple kit pieces on a grid. Whole buildings inside AND out, not facades.
2. **Hero piece**: polish ONE piece (e.g. one wall) to final quality. It sets the style for the whole kit.
   Only then make the rest of the kit match it.

## Kit rules
- Every piece on a grid (e.g. 4 studs), only 90° turns, one size per module, no pieces clipping
  through each other. Tag pieces with CollectionService (Kit, Module).

## Check the slice at avatar scale BEFORE duplicating it
- Doors the avatar actually fits through. A walkable route with no blocking parts and no step too high.
- Interiors tall enough and reachable from the route.
- Four eye-height viewpoints (entrance, route, interior, scale shot): screenshot each one.
Fix until it passes, then duplicate modules to fill the map.

## Comparing versions fairly
Only compare variants made from the **same reference**, captured from the **same viewpoints**,
scored on the **same criteria**. Different concept art per variant = an unfair comparison.
