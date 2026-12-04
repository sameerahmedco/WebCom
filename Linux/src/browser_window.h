#pragma once
#include "storage.h"
#include "history_model.h"
#include "bookmarks.h"
#include "recently_closed_model.h"
#include "saved_sessions.h"
#include "search_preferences.h"
#include "home_preferences.h"
#include <QMainWindow>
#include <QPointer>
#include <QVector>
#include <QUrl>
#include <QByteArray>
#include <QStringList>
#include <filesystem>
#include <memory>
#include <deque>
#include <cstdint>
class QPoint;class QTabWidget;class QLineEdit;class QComboBox;class QWebEngineView;class QToolBar;class QAction;class ProfileRuntime;class QWebEngineDownloadRequest;
class BrowserWindow final : public QMainWindow {
public:
    explicit BrowserWindow(bool privateMode=false,QWidget* parent=nullptr);
    ~BrowserWindow() override;
    QWebEngineView* createTab(const QString& address=QStringLiteral("webcom:newtab"),bool select=true);
    void navigateInternal(const QString& route);
    void openExternalUrls(const QStringList& urls);
protected:
    void closeEvent(QCloseEvent* event) override;
private:
    struct DownloadItem{QString source;QString path;QString state;quint64 startedMs=0;};
    std::filesystem::path root_;webcom::AppState state_;std::string profileName_="Default";bool privateMode_=false;
    std::unique_ptr<ProfileRuntime> runtime_;QTabWidget* tabs_=nullptr;QLineEdit* omnibox_=nullptr;QComboBox* workspace_=nullptr;QToolBar* toolbar_=nullptr;
    QVector<DownloadItem> downloads_;std::deque<std::uint64_t> downloadPrompts_;std::vector<webcom::HistoryRecord> history_;std::vector<webcom::Bookmark> bookmarks_;std::vector<std::string> explicitBookmarkFolders_;std::vector<webcom::RecentlyClosedEntry> recentlyClosed_;std::vector<webcom::NamedSession> sessions_;webcom::SearchPreferences searchPrefs_;webcom::HomePreferences homePrefs_;
    QAction* verticalTabsAction_=nullptr;QAction* profileAction_=nullptr;QPointer<QWebEngineView> splitPeer_;
    bool previousRuntimeUnclean_=false;bool runtimeSessionStarted_=false;bool cleanShutdownRecorded_=false;bool stateRecovered_=false;bool firstRunWelcomePending_=false;
    QWebEngineView* currentView() const;webcom::SavedProfile* currentSavedProfile();const webcom::SavedProfile* currentSavedProfile() const;
    void buildUi();void buildMenus();void showProfilePopup();void connectProfile();void releaseWebEngineViews();void switchProfile(const std::string& name);void reloadProfileData();void applyWorkspaceVisibility();void syncStateFromUi();void saveState();void recordCleanShutdown();
    void navigate(QString input);void closeTab(int index);void onCurrentTabChanged(int index);void updateChrome();void recordHistory(QWebEngineView* view);void saveHistory();
    QString internalHtml(const QString& route);QString pageShell(const QString& title,const QString& body) const;QString esc(const QString& text) const;QString appDataPath() const;
    void addBookmark();void showBookmarkManager();void importBookmarks();void exportBookmarks();void showHistoryManager();void addHomeShortcut();void siteInfo();void openSplitView();void showBookmarks();void showHistory();void showDownloads();void showSessions();void showExtensions();void showPrivacy();void showSettings();void showProfiles();void showWelcome();void showRecovery();void showDiagnostics();void showAbout();
    void addWorkspace();void saveSession();void restoreSession(int index);void closeDuplicateTabs();void sleepOtherTabs();void toggleVerticalTabs();
    void showTabSearch();void reopenClosedTab();void duplicateTab(int index=-1);void togglePinTab(int index=-1);void toggleKeepAwakeTab(int index=-1);void toggleMuteTab(int index=-1);void showTabContextMenu(const QPoint& pos);void moveTabToWorkspace(int index,const QString& workspace);void closeOtherTabs(int index);void closeTabsToRight(int index);
    void focusOmnibox();void findInPage();void zoomIn();void zoomOut();void zoomReset();void savePagePdf();
    void captureViewport();void readerMode();
    void exportProfileBackup(bool includeActivity);void restoreProfileBackup();void chooseSearchProvider();void toggleAdBlockForSite();void refreshBlockerExceptions();void loadBundledBlocker();
    void clearBrowsingData();void clearHistoryRange(webcom::PrivacyCleanupRange range);void clearEngineData(bool cookies,bool cache);void installExtension();
    void checkForUpdates();void processVerifiedManifest(const QByteArray& manifest);void downloadVerifiedUpdate(const QUrl& url,const QByteArray& expectedSha256,qint64 expectedBytes);bool updateEndpointConfigured() const;
    bool isDefaultBrowser() const;void makeDefaultBrowser();void exportRecoveryReport();
    void onDownload(QWebEngineDownloadRequest* item);void openPrivateWindow();
};
