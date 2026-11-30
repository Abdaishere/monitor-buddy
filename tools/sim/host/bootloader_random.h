#pragma once
// The simulator's esp_random() needs no entropy source.
inline void bootloader_random_enable() {}
inline void bootloader_random_disable() {}
