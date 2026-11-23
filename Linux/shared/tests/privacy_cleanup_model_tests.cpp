#include "privacy_cleanup_model.h"

#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>

namespace {
int checks=0, failures=0;
void Check(bool value,const char* label){++checks;if(!value){++failures;std::cerr<<"FAIL: "<<label<<'\n';}}
}

int main(){
    using namespace webcom;
    constexpr std::uint64_t hour=60ull*60ull*1000ull;
    constexpr std::uint64_t day=24ull*hour;
    constexpr std::uint64_t now=100ull*day;

    Check(PrivacyCleanupRangeLabel(PrivacyCleanupRange::LastHour)==L"Last hour","last-hour label");
    Check(PrivacyCleanupRangeLabel(PrivacyCleanupRange::Last24Hours)==L"Last 24 hours","24-hour label");
    Check(PrivacyCleanupRangeLabel(PrivacyCleanupRange::Last7Days)==L"Last 7 days","7-day label");
    Check(PrivacyCleanupRangeLabel(PrivacyCleanupRange::Last4Weeks)==L"Last 4 weeks","4-week label");
    Check(PrivacyCleanupRangeLabel(PrivacyCleanupRange::AllTime)==L"All time","all-time label");
    Check(PrivacyCleanupStartMs(PrivacyCleanupRange::LastHour,now)==now-hour,"last-hour start");
    Check(PrivacyCleanupStartMs(PrivacyCleanupRange::Last24Hours,now)==now-day,"24-hour start");
    Check(PrivacyCleanupStartMs(PrivacyCleanupRange::Last7Days,now)==now-7*day,"7-day start");
    Check(PrivacyCleanupStartMs(PrivacyCleanupRange::Last4Weeks,now)==now-28*day,"4-week start");
    Check(PrivacyCleanupStartMs(PrivacyCleanupRange::AllTime,now)==0,"all-time starts at epoch");
    Check(PrivacyCleanupInRange(now-hour,PrivacyCleanupRange::LastHour,now),"range start inclusive");
    Check(PrivacyCleanupInRange(now,PrivacyCleanupRange::LastHour,now),"range now inclusive for WebCom metadata");
    Check(!PrivacyCleanupInRange(now-hour-1,PrivacyCleanupRange::LastHour,now),"older timestamp excluded");
    Check(PrivacyCleanupInRange(1,PrivacyCleanupRange::AllTime,now),"all-time includes old metadata");
    Check(PrivacyCleanupEndUnixSeconds(now)>static_cast<double>(now)/1000.0,"WebView2 end is exclusive-safe");

    PrivacyCleanupSelection defaults;
    Check(defaults.history && defaults.cookies_site_data && defaults.cache && defaults.recently_closed,"safe common categories default on");
    Check(!defaults.passwords && !defaults.autofill && !defaults.download_history,"sensitive/secondary categories default off");
    Check(PrivacyCleanupHasSelection(defaults),"default cleanup has selection");
    PrivacyCleanupSelection empty; empty.history=false;empty.cookies_site_data=false;empty.cache=false;empty.recently_closed=false;
    Check(!PrivacyCleanupHasSelection(empty),"empty cleanup rejected");

    std::vector<CleanupTimestampRecord> records{{now-30*60*1000,true},{now-2*hour,true},{now-2*day,true},{now-60*day,true},{now-10*60*1000,false}};
    Check(CountCleanupRecords(records,PrivacyCleanupRange::LastHour,now)==1,"last hour preview ignores protected record");
    Check(CountCleanupRecords(records,PrivacyCleanupRange::Last24Hours,now)==2,"24-hour preview");
    Check(CountCleanupRecords(records,PrivacyCleanupRange::Last7Days,now)==3,"7-day preview");
    Check(CountCleanupRecords(records,PrivacyCleanupRange::AllTime,now)==4,"all-time preview");
    auto copy=records;
    Check(RemoveCleanupRecords(copy,PrivacyCleanupRange::Last24Hours,now)==2,"range removal count");
    Check(copy.size()==3,"range removal preserves old/protected records");
    Check(copy.back().removable==false,"protected record preserved");

    std::cout<<checks<<" privacy cleanup checks, "<<failures<<" failures\n";
    return failures==0?EXIT_SUCCESS:EXIT_FAILURE;
}
