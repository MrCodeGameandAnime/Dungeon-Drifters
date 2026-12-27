#ifndef DD_PRESENT_H
#define DD_PRESENT_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct DD_Bundle DD_Bundle;
typedef struct DD_Plan DD_Plan;

/* Native and wasm32 use this same 56-byte layout. Coordinates are logical pixels. */
typedef struct DD_Picture {
    uint32_t id, clip, frame, order;
    double x, y, width, height, opacity;
} DD_Picture;

typedef struct DD_Cue {
    uint32_t event, ms;
} DD_Cue;

/* Centered, aspect-preserving projection of the authored 1920x1080 scene. */
typedef struct DD_Viewport {
    double left, top, width, height, scale;
} DD_Viewport;

/* Earliest possible use on the shared scene/beat clock, rounded down. */
typedef struct DD_ClipUse {
    uint32_t clip, first_ms;
} DD_ClipUse;

enum { DD_OK = 0, DD_INVALID = -1, DD_CAPACITY = -2, DD_CANCELLED = -3, DD_MAX_CLIPS = 512 };

/* Inputs are UTF-8 JSON with explicit byte lengths, copied before return. */
DD_Bundle *dd_load(const char *json, size_t length);
DD_Plan *dd_prepare(const DD_Bundle *bundle, const char *json, size_t length);
const char *dd_error(void);
/* Matches the graphical scene's height fit with at most 5% side crop. */
int32_t dd_scene_viewport(double width, double height, DD_Viewport *output);
const char *dd_clip_name(const DD_Bundle *bundle, uint32_t clip);
const char *dd_name(const DD_Plan *plan, uint32_t id);
uint32_t dd_duration(const DD_Plan *plan);
/* Next authored stage boundary strictly after beat_ms, or duration at the end. */
uint32_t dd_next_boundary(const DD_Plan *plan, uint32_t beat_ms);
/* Conservative set of clip IDs this plan may emit, sorted and unique. */
int32_t dd_required_clips(const DD_Plan *plan, uint32_t *output, uint32_t capacity, uint32_t *required);
/* Same sorted union; conditional clips may be admitted earlier than needed. */
int32_t dd_clip_uses(const DD_Plan *plan, DD_ClipUse *output, uint32_t capacity, uint32_t *required);
/* Returns count or a negative error; required is set even when capacity is short. */
int32_t dd_sample(const DD_Plan *plan, uint32_t scene_ms, uint32_t beat_ms,
                  DD_Picture *output, uint32_t capacity, uint32_t *required);
/* Cursor is per plan. A short buffer never advances it. Silent skips consume cues. */
int32_t dd_advance(DD_Plan *plan, uint32_t beat_ms, int32_t silent,
                   DD_Cue *output, uint32_t capacity, uint32_t *required);
void dd_cancel(DD_Plan *plan);
void dd_release_plan(DD_Plan *plan);
/* Plans must be released before their bundle. */
void dd_release_bundle(DD_Bundle *bundle);

#ifdef __cplusplus
}
#endif
#endif
