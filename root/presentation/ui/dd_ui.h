#ifndef DD_UI_H
#define DD_UI_H

#ifdef __cplusplus
extern "C" {
#endif

typedef struct DD_UI DD_UI;

/* Each surface owns one handle. The frame string is borrowed until the next
   update, event, or destroy. Reading a frame does not change the surface. */
DD_UI* dd_ui_create(void);
void dd_ui_destroy(DD_UI* ui);

/* Accepts a normalized proof snapshot or an overworld snapshot with a raw
   Python "view" and logical width, height, scale and insets. Frames expose
   bindings by node ID; their command payloads are never executed here.
   Returns 1 for a valid snapshot, 0 for an invalid snapshot. An invalid
   snapshot deactivates the surface so stale controls cannot dispatch. */
int dd_ui_update(DD_UI* ui, const char* snapshot_utf8_json);

/* Returns 1 only when a command is emitted. The frame then includes command,
   command_token and command_valid. Updates never acknowledge a command.
   Send {"type":"ack","token":...,"outcome":"accepted"|"rejected"|"cancelled"}
   to release the matching command. Stale acknowledgments have no effect.
   A command invalidated by a changed snapshot cannot become valid again. */
int dd_ui_event(DD_UI* ui, const char* event_utf8_json);
const char* dd_ui_frame(DD_UI* ui);

/* Projects one authoritative result event into scene-space feedback.
   The returned JSON array is borrowed until the next feedback call or destroy. */
const char* dd_ui_feedback(DD_UI* ui, const char* event_and_anchors_utf8_json);

#ifdef __cplusplus
}
#endif

#endif
