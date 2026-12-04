#include "internal_navigation_policy.h"
#include <cassert>
int main(){
    using webcom::linuxhost::MayFollowRendererInternalLink;
    // A remote document, script navigation, popup or subframe may NEVER
    // request a privileged webcom: command, even if a URL was clicked.
    for(int trusted=0;trusted<2;++trusted)
        for(int clicked=0;clicked<2;++clicked)
            for(int main_frame=0;main_frame<2;++main_frame)
                assert(MayFollowRendererInternalLink(trusted,clicked,main_frame)==
                       (trusted && clicked && main_frame));
    return 0;
}
