#include "download_safety_policy.h"
#include <cassert>
#include <deque>
#include <string>
int main() {
    using namespace webcom::linuxhost;
    assert(IsSafeSuggestedDownloadName("document.pdf"));
    assert(IsSafeSuggestedDownloadName("photo (2).png"));
    for (const char* bad : {"", ".", "..", "../escape", "..\\escape", "/tmp/file", "a\nb"})
        assert(!IsSafeSuggestedDownloadName(bad));
    assert(!IsSafeSuggestedDownloadName(std::string(256, 'x')));
    std::deque<std::uint64_t> prompts;
    for (std::uint64_t i = 0; i < kMaxDownloadPromptsPerMinute; ++i)
        assert(MayPromptForDownload(prompts, 1000 + i));
    assert(!MayPromptForDownload(prompts, 1006));
    assert(MayPromptForDownload(prompts, 61005));
    assert(prompts.size() == 1);
    // Clock rollback must not accidentally preserve stale allowance.
    assert(MayPromptForDownload(prompts, 30));
    assert(prompts.size() == 1);
}
