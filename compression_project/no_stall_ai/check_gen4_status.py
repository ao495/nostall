#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json

evo = json.load(open('nostall_os/state/law_evolution_history.json', 'r', encoding='utf-8'))
gen4 = evo['generation_timeline'][4]

print('[GEN-4 ANALYSIS]')
print('Population: %d -> %d (net +%d)' % (gen4['laws_before'], gen4['laws_after'], gen4['laws_after'] - gen4['laws_before']))
print('Mutations: +%d, Retired: %d' % (gen4['mutations_created'], gen4['retired']))
print('Confidence: %.4f -> %.4f (delta: %.4f)' % (gen4['avg_confidence_before'], gen4['avg_confidence_after'], gen4['confidence_delta']))
print('High performers: %d' % gen4['high_performers'])
print('Timestamp: %s' % gen4['timestamp'])
print('')
print('[PROGRESSION]')
for i, g in enumerate(evo['generation_timeline'][:5]):
    print('Gen-%d: %3d -> %3d (+%2d mut, -%d ret)' % (i, g['laws_before'], g['laws_after'], g['mutations_created'], g['retired']))

print('')
print('[ANALYSIS]')
if gen4['confidence_delta'] == 0.0:
    print('WARNING: Confidence NOT updated (delta = 0)')
    print('This means success_rate data was not applied')
if gen4['retired'] == 0:
    print('INFO: No laws retired at Gen-4')
    print('Expected: 3-8 retirements for first empirical selection')
