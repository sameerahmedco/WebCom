// Compile-only Windows/MSVC regression smoke. This intentionally mirrors the
// Win32/GDI+/startup types that previously failed late in full browser builds.
#include "dark_menu.h"
#include "storage.h"

#include <algorithm>
#include <cstdint>
#include <gdiplus.h>
#include <type_traits>
#include <utility>
#include <windows.h>

namespace webcom::msvc_smoke {

static_assert(std::is_same_v<decltype(POINT{}.x), LONG>, "POINT coordinates must remain Win32 LONG values");
static_assert(std::is_same_v<std::underlying_type_t<StartupMode>, std::uint8_t>,
              "StartupMode persistence width must remain stable");

LONG ClampPointCoordinate(LONG value, LONG low, LONG high) {
    return std::clamp<LONG>(value, low, high);
}

void DrawPointLine(Gdiplus::Graphics& graphics, Gdiplus::Pen& pen, POINT a, POINT b) {
    graphics.DrawLine(&pen,
                      static_cast<INT>(a.x), static_cast<INT>(a.y),
                      static_cast<INT>(b.x), static_cast<INT>(b.y));
}

SavedProfile SeedUiProfileForCompileSmoke() {
    SavedProfile profile;
    profile.name = "MSVC smoke";
    profile.startup_mode = StartupMode::Continue;
    profile.workspaces = {{"Main", 0}};
    profile.active_workspace = "Main";
    return profile;
}

MenuItem MakeWorkspaceCommandForCompileSmoke(UINT id, std::wstring text, bool enabled) {
    return MenuItem{id, std::move(text), L"", L"", enabled};
}

} // namespace webcom::msvc_smoke
