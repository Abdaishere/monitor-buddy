#pragma once
#include <stddef.h>
#include <stdint.h>

uint32_t esp_random();
// Its own sequence: esp_random()'s seeded one, which the golden pictures follow, stays as it is.
void esp_fill_random(void *buf, size_t len);
