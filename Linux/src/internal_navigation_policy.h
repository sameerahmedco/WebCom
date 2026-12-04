#pragma once
// Portable fail-closed boundary for renderer-originated browser commands.
// Explicit, trusted chrome/omnibox calls are outside this renderer policy.
namespace webcom::linuxhost {
constexpr bool MayFollowRendererInternalLink(bool trusted_internal_document,
                                              bool user_clicked_link,
                                              bool main_frame) noexcept {
    return trusted_internal_document && user_clicked_link && main_frame;
}
}
