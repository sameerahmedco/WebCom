#include "browser_window.h"
#include "browser_page.h"
#include "profile_runtime.h"
#include "adblock_interceptor.h"
#include "linux_storage.h"
#include "safe_user_export.h"
#include "linux_desktop_integration.h"
#include "update_signature.h"
#include "download_safety_policy.h"
#include "onboarding_model.h"
#include "runtime_log.h"
#include "reliability_report_model.h"
#include "core.h"
#include "profile_backup_model.h"
#include "privacy_cleanup_model.h"
#include "tab_batch_model.h"
#include <QApplication>
#include <QTabWidget>
#include <QTabBar>
#include <QLineEdit>
#include <QComboBox>
#include <QToolBar>
#include <QMenuBar>
#include <QMenu>
#include <QWidgetAction>
#include <QPixmap>
#include <QIcon>
#include <QFont>
#include <QPainter>
#include <QStyle>
#include <QAction>
#include <QWebEngineView>
#include <QWebEnginePage>
#include <QWebEngineProfile>
#include <QWebEngineSettings>
#include <QWebEngineDownloadRequest>
#include <QWebEngineCookieStore>
#include <QWebEngineExtensionManager>
#include <QWebEngineExtensionInfo>
#include <QFileDialog>
#include <QInputDialog>
#include <QMessageBox>
#include <QStandardPaths>
#include <QDesktopServices>
#include <QUrlQuery>
#include <QCloseEvent>
#include <QDateTime>
#include <QFileInfo>
#include <QDir>
#include <QClipboard>
#include <QStatusBar>
#include <QSet>
#include <QMap>
#include <QKeySequence>
#include <QDockWidget>
#include <QDialog>
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QListWidget>
#include <QPushButton>
#include <QLabel>
#include <QShortcut>
#include <QImage>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QCryptographicHash>
#include <QSaveFile>
#include <QBuffer>
#include <QPointer>
#include <QProcess>
#include <QVersionNumber>
#include <algorithm>
#include <fstream>
#include <sstream>
#include <memory>

using namespace webcom;
#ifndef WEBCOM_LINUX_UPDATE_PUBKEY_HEX
#define WEBCOM_LINUX_UPDATE_PUBKEY_HEX ""
#endif
namespace {
QString Q(const std::string& v){return QString::fromUtf8(v);}std::string S(const QString& v){return v.toUtf8().toStdString();}
std::wstring W(const QString& v){return v.toStdWString();}
quint64 NowMs(){return static_cast<quint64>(QDateTime::currentMSecsSinceEpoch());}
QString LowerProfile(QString s){return s.toLower();}
QIcon ProfileAvatarIcon(const QString& name){
    static constexpr QRgb shades[]={0xff2396a7,0xff6d4caf,0xffbd6736,0xffb23f82,
                                    0xff486eae,0xff4a906f,0xff8169a6,0xffbb8b32};
    unsigned id=0;
    for(const auto c:name)id=id*33u+c.unicode();
    QPixmap picture(28,28);picture.fill(Qt::transparent);
    QPainter painter(&picture);painter.setRenderHint(QPainter::Antialiasing);
    painter.setPen(Qt::NoPen);painter.setBrush(QColor::fromRgba(shades[id%8]));
    painter.drawEllipse(QRectF(2,2,24,24));
    QFont font=painter.font();font.setPixelSize(13);font.setBold(true);painter.setFont(font);
    painter.setPen(Qt::white);painter.drawText(picture.rect(),Qt::AlignCenter,name.left(1).toUpper());
    return QIcon(picture);
}
QIcon MoreMenuIcon(){
    QPixmap picture(24,24);picture.fill(Qt::transparent);
    QPainter painter(&picture);painter.setRenderHint(QPainter::Antialiasing);
    painter.setPen(Qt::NoPen);painter.setBrush(QColor(207,214,223));
    for(int y:{5,12,19})painter.drawEllipse(QPointF(12,y),1.8,1.8);
    return QIcon(picture);
}
}

BrowserWindow::BrowserWindow(bool privateMode,QWidget* parent):QMainWindow(parent),root_(privateMode?std::filesystem::path{}:webcom::linuxhost::DataRoot()),privateMode_(privateMode){
    // Private windows must not read saved normal-profile metadata or start a
    // writable normal profile session. They get a fresh in-memory default state.
    if(!privateMode_){
        bool recovered=false;
        state_=LoadState(root_,&recovered);
        stateRecovered_=recovered;
    }
    if(state_.profiles.empty())state_.profiles.push_back({"Default"});
    profileName_=state_.active_profile.empty()?"Default":state_.active_profile;
    if(!privateMode_){const auto onboarding=LoadOnboardingState(root_);firstRunWelcomePending_=!onboarding.welcome_seen;runtimeSessionStarted_=BeginRuntimeSession(root_,QCoreApplication::applicationVersion().toStdString(),&previousRuntimeUnclean_,nullptr);if(previousRuntimeUnclean_)AppendRuntimeLog(root_,RuntimeLogLevel::Warning,"session.recovery_surface","Linux host will expose recovery and diagnostics",nullptr);}
    buildUi();switchProfile(profileName_);
    if(!privateMode_){
        if(previousRuntimeUnclean_){createTab(QStringLiteral("webcom:recovery"),true);statusBar()->showMessage("The previous WebCom session did not record a clean shutdown. Recovery details are available.",9000);}
        else if(firstRunWelcomePending_){createTab(QStringLiteral("webcom:welcome"),true);std::string ignored;SaveOnboardingState(root_,{true},&ignored);firstRunWelcomePending_=false;}
        else if(stateRecovered_)statusBar()->showMessage("Recovered WebCom profile metadata from the last validated generation.",8000);
    }
    resize(1280,820);setMinimumSize(760,520);setWindowTitle(privateMode_?"WebCom Private":"WebCom");
}
BrowserWindow::~BrowserWindow(){
    if(!privateMode_){saveState();recordCleanShutdown();}
    // Owned renderers must be gone BEFORE the WebEngine profile is destroyed;
    // otherwise shutdown/profile changes may crash or keep Chromium processes alive.
    releaseWebEngineViews();
    runtime_.reset();
}
QString BrowserWindow::appDataPath() const{return QString::fromStdString(root_.string());}
QWebEngineView* BrowserWindow::currentView() const{return qobject_cast<QWebEngineView*>(tabs_->currentWidget());}
void BrowserWindow::openExternalUrls(const QStringList& urls){showNormal();raise();activateWindow();for(const auto& value:urls){const QUrl url(value);if(url.isValid()&&(url.scheme()==QStringLiteral("http")||url.scheme()==QStringLiteral("https")))createTab(url.toString(),true);}}
SavedProfile* BrowserWindow::currentSavedProfile(){auto it=std::find_if(state_.profiles.begin(),state_.profiles.end(),[&](const auto& p){return p.name==profileName_;});return it==state_.profiles.end()?nullptr:&*it;}
const SavedProfile* BrowserWindow::currentSavedProfile() const{auto it=std::find_if(state_.profiles.begin(),state_.profiles.end(),[&](const auto& p){return p.name==profileName_;});return it==state_.profiles.end()?nullptr:&*it;}

void BrowserWindow::buildUi(){
    tabs_=new QTabWidget(this);tabs_->setDocumentMode(true);tabs_->setTabsClosable(true);tabs_->setMovable(true);setCentralWidget(tabs_);
    toolbar_=addToolBar("Navigation");toolbar_->setMovable(false);toolbar_->setToolButtonStyle(Qt::ToolButtonIconOnly);
    auto* back=toolbar_->addAction("Back");auto* forward=toolbar_->addAction("Forward");auto* reload=toolbar_->addAction("Reload");auto* home=toolbar_->addAction("New Tab");
    omnibox_=new QLineEdit(this);omnibox_->setClearButtonEnabled(true);omnibox_->setPlaceholderText("Search Google or type a URL");toolbar_->addWidget(omnibox_);
    workspace_=new QComboBox(this);workspace_->setMinimumWidth(130);toolbar_->addWidget(workspace_);
    auto* star=toolbar_->addAction("Bookmark");
    profileAction_=toolbar_->addAction("D");
    profileAction_->setIcon(ProfileAvatarIcon(QStringLiteral("Default")));
    profileAction_->setToolTip("WebCom profiles");
    profileAction_->setStatusTip("Open WebCom profile switcher");
    auto* menu=toolbar_->addAction("Menu");menu->setText(QStringLiteral("\u22EE"));
    menu->setIcon(MoreMenuIcon());
    menu->setToolTip("Customize and control WebCom");
    connect(back,&QAction::triggered,this,[this]{if(auto*v=currentView())v->back();});connect(forward,&QAction::triggered,this,[this]{if(auto*v=currentView())v->forward();});connect(reload,&QAction::triggered,this,[this]{if(auto*v=currentView())v->reload();});connect(home,&QAction::triggered,this,[this]{createTab();});connect(star,&QAction::triggered,this,[this]{addBookmark();});
    connect(omnibox_,&QLineEdit::returnPressed,this,[this]{navigate(omnibox_->text());});connect(tabs_,&QTabWidget::currentChanged,this,&BrowserWindow::onCurrentTabChanged);connect(tabs_,&QTabWidget::tabCloseRequested,this,&BrowserWindow::closeTab);connect(workspace_,&QComboBox::currentTextChanged,this,[this](const QString& name){if(auto*p=currentSavedProfile()){p->active_workspace=S(name);applyWorkspaceVisibility();saveState();}});
    tabs_->tabBar()->setContextMenuPolicy(Qt::CustomContextMenu);connect(tabs_->tabBar(),&QWidget::customContextMenuRequested,this,&BrowserWindow::showTabContextMenu);
    new QShortcut(QKeySequence("Ctrl+L"),this,[this]{focusOmnibox();});new QShortcut(QKeySequence("Ctrl+Shift+A"),this,[this]{showTabSearch();});new QShortcut(QKeySequence("Ctrl+Shift+T"),this,[this]{reopenClosedTab();});
    new QShortcut(QKeySequence::Find,this,[this]{findInPage();});new QShortcut(QKeySequence("Ctrl++"),this,[this]{zoomIn();});new QShortcut(QKeySequence("Ctrl+-"),this,[this]{zoomOut();});new QShortcut(QKeySequence("Ctrl+0"),this,[this]{zoomReset();});
    buildMenus();
    connect(profileAction_,&QAction::triggered,this,[this]{showProfilePopup();});
    connect(menu,&QAction::triggered,this,[this]{
        if(auto*m=menuBar()->findChild<QMenu*>("mainMenu"))
            m->popup(toolbar_->mapToGlobal(QPoint(toolbar_->width()-m->sizeHint().width(),toolbar_->height())));
    });
    // The top-right controls now own navigation, as in the new browser chrome.
    // The conventional menubar remains an internal action host for shortcuts.
    menuBar()->hide();
}

// Popups use Qt widgets and QAction signals; this is presentation-only and
// reuses the existing browser/profile commands and WebEngine runtime.
namespace {
void StyleWebComPopup(QMenu& menu) {
    menu.setMinimumWidth(362);
    menu.setStyleSheet(R"CSS(
        QMenu { background: #1d1e21; color: #edf0f5; border: 1px solid #464950;
                border-radius: 14px; padding: 8px 0; }
        QMenu::item { background: #292b30; color: #edf0f5; padding: 10px 16px;
                      margin: 1px 11px; border-radius: 9px; min-height: 20px; }
        QMenu::item:selected { background: #41464d; }
        QMenu::item:disabled { color: #7b828c; }
        QMenu::separator { height: 9px; background: transparent; }
    )CSS");
}
void AddWebComSection(QMenu* menu,const QString& title) {
    auto* label=new QLabel(title,menu);
    label->setStyleSheet("color:#aeb5c0;font:600 11px 'Segoe UI',sans-serif;"
                         "padding:12px 16px 4px;background:#1d1e21;");
    auto* action=new QWidgetAction(menu);
    action->setDefaultWidget(label);
    menu->addAction(action);
}
QPushButton* AddWebComProfileCard(QMenu* menu,QString name,QString detail) {
    auto* card=new QPushButton(menu);
    card->setObjectName("webcomProfileCard");
    card->setMinimumHeight(77);
    card->setStyleSheet("QPushButton#webcomProfileCard{background:#2a2c30;border:0;"
                        "border-radius:13px;margin:5px 12px;padding:8px;text-align:left;}"
                        "QPushButton#webcomProfileCard:hover{background:#3c424a;}");
    auto* row=new QHBoxLayout(card);row->setContentsMargins(13,4,13,4);row->setSpacing(12);
    auto* avatar=new QLabel(name.left(1).toUpper(),card);
    avatar->setObjectName("profileAvatar");
    avatar->setFixedSize(42,42);avatar->setAlignment(Qt::AlignCenter);
    avatar->setAttribute(Qt::WA_TransparentForMouseEvents);
    avatar->setStyleSheet("background:#2396a7;color:white;border-radius:21px;font-weight:700;font-size:18px;");
    row->addWidget(avatar);
    auto* labels=new QWidget(card);
    labels->setAttribute(Qt::WA_TransparentForMouseEvents);
    auto* column=new QVBoxLayout(labels);column->setContentsMargins(0,0,0,0);column->setSpacing(2);
    auto* title=new QLabel(name,labels);title->setObjectName("profileTitle");
    title->setStyleSheet("color:#eef0f4;font-weight:600;font-size:13px;");
    title->setWordWrap(false);
    auto* subtitle=new QLabel(detail,labels);
    subtitle->setStyleSheet("color:#abb5c2;font-size:11px;");
    column->addWidget(title);column->addWidget(subtitle);row->addWidget(labels,1);
    auto* arrow=new QLabel(QStringLiteral("\u203A"),card);
    arrow->setStyleSheet("color:#aeb5c0;font-size:20px;");row->addWidget(arrow);
    auto* action=new QWidgetAction(menu);action->setDefaultWidget(card);menu->addAction(action);
    return card;
}
QPushButton* WebComTile(QWidget* parent,const QString& text) {
    auto* button=new QPushButton(text,parent);
    button->setMinimumHeight(64);
    button->setStyleSheet("QPushButton{background:#292e35;color:#d6e7ff;border:1px solid #2d648a;"
                          "border-radius:12px;font-size:12px;padding:5px;}"
                          "QPushButton:hover{background:#34475a;border-color:#79bbff;}"
                          "QPushButton:focus{border:2px solid #b0d7ff;}");
    return button;
}
}

void BrowserWindow::buildMenus(){
    auto* main=menuBar()->addMenu("WebCom");main->setObjectName("mainMenu");
    StyleWebComPopup(*main);
    auto add=[&](QString label,QKeySequence key,auto fn){
        auto* action=main->addAction(label);
        if(!key.isEmpty())action->setShortcut(key);
        connect(action,&QAction::triggered,this,fn);
        return action;
    };
    // Default-browser banner.
    auto* banner=new QWidget(main);
    auto* bannerLayout=new QHBoxLayout(banner);
    bannerLayout->setContentsMargins(13,4,13,4);
    auto* setDefault=new QPushButton("Set WebCom as your default browser",banner);
    setDefault->setMinimumHeight(41);
    setDefault->setStyleSheet("QPushButton{background:#155584;color:white;border:0;border-radius:11px;"
        "font-weight:600;text-align:left;padding:9px 14px;}"
        "QPushButton:hover{background:#2372a8;}");
    bannerLayout->addWidget(setDefault);
    auto* bannerAction=new QWidgetAction(main);bannerAction->setDefaultWidget(banner);main->addAction(bannerAction);
    connect(setDefault,&QPushButton::clicked,this,[this,main]{main->hide();makeDefaultBrowser();});

    // Chrome-style quick actions without changing existing profile/window semantics.
    auto* quick=new QWidget(main);auto* quickRow=new QHBoxLayout(quick);
    quickRow->setContentsMargins(13,3,13,3);quickRow->setSpacing(7);
    auto* newTab=WebComTile(quick,QStringLiteral("\uFF0B\nNew tab"));
    auto* profiles=WebComTile(quick,QStringLiteral("\u25C9\nProfiles"));
    auto* privateWindow=WebComTile(quick,QStringLiteral("\u263E\nPrivate window"));
    for(auto* button:{newTab,profiles,privateWindow})quickRow->addWidget(button,1);
    auto* quickAction=new QWidgetAction(main);quickAction->setDefaultWidget(quick);main->addAction(quickAction);
    connect(newTab,&QPushButton::clicked,this,[this,main]{main->hide();createTab();});
    connect(profiles,&QPushButton::clicked,this,[this,main]{main->hide();showProfilePopup();});
    connect(privateWindow,&QPushButton::clicked,this,[this,main]{main->hide();openPrivateWindow();});

    AddWebComSection(main,"Your WebCom");
    auto* current=AddWebComProfileCard(main,Q(profileName_),"Local profile  |  Switch or manage");
    connect(current,&QPushButton::clicked,this,[this,main]{main->hide();showProfilePopup();});
    connect(main,&QMenu::aboutToShow,this,[this,current]{
        if(auto* label=current->findChild<QLabel*>("profileTitle"))label->setText(Q(profileName_));
        if(auto* avatar=current->findChild<QLabel*>("profileAvatar"))avatar->setText(Q(profileName_).left(1).toUpper());
    });
    add("Passwords and autofill",{},[this]{navigateInternal("webcom:passwords");});
    add("History",QKeySequence("Ctrl+H"),[this]{showHistory();});
    add("Downloads",QKeySequence("Ctrl+J"),[this]{showDownloads();});
    add("Bookmarks",QKeySequence("Ctrl+Shift+O"),[this]{showBookmarks();});
    add("Search tabs and groups",QKeySequence("Ctrl+Shift+A"),[this]{showTabSearch();});
    add("Extensions",{},[this]{showExtensions();});
    add("Delete browsing data",QKeySequence("Ctrl+Shift+Del"),[this]{clearBrowsingData();});

    AddWebComSection(main,"Tools and actions");
    auto* zoom=new QWidget(main);auto* zoomLayout=new QHBoxLayout(zoom);
    zoomLayout->setContentsMargins(16,4,16,4);zoomLayout->setSpacing(8);
    auto* zoomText=new QLabel("Zoom",zoom);zoomText->setStyleSheet("color:#edf0f5;");
    auto* minus=new QPushButton("-",zoom);auto* percent=new QPushButton("100%",zoom);
    auto* plus=new QPushButton("+",zoom);auto* full=new QPushButton("[]",zoom);
    for(auto* button:{minus,percent,plus,full}){
        button->setFixedHeight(30);button->setMinimumWidth(button==percent?56:32);
        button->setStyleSheet("QPushButton{background:#383c42;color:#ecf0f6;border:0;border-radius:15px;}"
            "QPushButton:hover{background:#506074;}");
    }
    zoomLayout->addWidget(zoomText,1);zoomLayout->addWidget(minus);
    zoomLayout->addWidget(percent);zoomLayout->addWidget(plus);zoomLayout->addWidget(full);
    auto* zoomAction=new QWidgetAction(main);zoomAction->setDefaultWidget(zoom);main->addAction(zoomAction);
    connect(main,&QMenu::aboutToShow,this,[this,percent]{
        percent->setText(QString::number(qRound((currentView()?currentView()->zoomFactor():1.0)*100))+"%");
    });
    connect(minus,&QPushButton::clicked,this,[this]{zoomOut();});
    connect(plus,&QPushButton::clicked,this,[this]{zoomIn();});
    connect(percent,&QPushButton::clicked,this,[this]{zoomReset();});
    connect(full,&QPushButton::clicked,this,[this,main]{main->hide();isFullScreen()?showNormal():showFullScreen();});
    // Keep the root panel close to one screen at 100% / 125% scaling; the
    // lower-frequency tools retain their existing handlers in grouped menus.
    auto* findMenu=main->addMenu("Find and edit");
    StyleWebComPopup(*findMenu);
    auto addFind=[&](QString label,QKeySequence key,auto fn){
        auto* action=findMenu->addAction(label);
        if(!key.isEmpty())action->setShortcut(key);
        connect(action,&QAction::triggered,this,fn);
        return action;
    };
    addFind("Find in page",QKeySequence::Find,[this]{findInPage();});
    addFind("Reader mode",QKeySequence("F9"),[this]{readerMode();});
    auto* captureMenu=main->addMenu("Capture and save");
    StyleWebComPopup(*captureMenu);
    auto addCapture=[&](QString label,QKeySequence key,auto fn){
        auto* action=captureMenu->addAction(label);
        if(!key.isEmpty())action->setShortcut(key);
        connect(action,&QAction::triggered,this,fn);
        return action;
    };
    addCapture("Save page as PDF",QKeySequence("Ctrl+Shift+P"),[this]{savePagePdf();});
    addCapture("Capture screenshot",QKeySequence("Ctrl+Shift+S"),[this]{captureViewport();});
    addCapture("Site information",{},[this]{siteInfo();});
    add("Split view",QKeySequence("Ctrl+Shift+2"),[this]{openSplitView();});

    auto* moreTools=main->addMenu("More tools and privacy");
    StyleWebComPopup(*moreTools);
    auto addMore=[&](QString label,QKeySequence key,auto fn){
        auto* action=moreTools->addAction(label);
        if(!key.isEmpty())action->setShortcut(key);
        connect(action,&QAction::triggered,this,fn);
        return action;
    };
    addMore("Saved sessions",{},[this]{showSessions();});
    addMore("New workspace",{},[this]{addWorkspace();});
    addMore("Save current session",{},[this]{saveSession();});
    addMore("Close duplicate tabs",{},[this]{closeDuplicateTabs();});
    addMore("Sleep other tabs",{},[this]{sleepOtherTabs();});
    verticalTabsAction_=addMore("Vertical tabs",QKeySequence("Ctrl+Shift+V"),[this]{toggleVerticalTabs();});
    verticalTabsAction_->setCheckable(true);
    addMore("Search engine",{},[this]{chooseSearchProvider();});
    addMore("Install extension",{},[this]{installExtension();});
    addMore("Pause/resume ad blocker for this site",{},[this]{toggleAdBlockForSite();});
    addMore("Privacy manager",{},[this]{showPrivacy();});
    addMore("Profile backup (full)",{},[this]{exportProfileBackup(true);});
    addMore("Profile backup (privacy-light)",{},[this]{exportProfileBackup(false);});
    addMore("Restore profile backup",{},[this]{restoreProfileBackup();});
    addMore("Reopen closed tab",QKeySequence("Ctrl+Shift+T"),[this]{reopenClosedTab();});
    addMore("Close tab",QKeySequence::Close,[this]{closeTab(tabs_->currentIndex());});
    addMore("Check for updates",{},[this]{checkForUpdates();});
    addMore("Recovery and diagnostics",{},[this]{showRecovery();});
    addMore("Developer tools",QKeySequence("F12"),[this]{
        if(auto*v=currentView()){
            auto* dev=new QWebEngineView(this);dev->setAttribute(Qt::WA_DeleteOnClose);
            dev->setWindowFlag(Qt::Window);dev->setPage(new QWebEnginePage(runtime_->profile(),dev));
            v->page()->setDevToolsPage(dev->page());dev->resize(1000,700);dev->show();
        }
    });

    AddWebComSection(main,"WebCom");
    add("Settings",{},[this]{showSettings();});
    add("Help and getting started",{},[this]{showWelcome();});
    add("About WebCom",{},[this]{showAbout();});
    add("Exit",{},[this]{close();});
}

void BrowserWindow::showProfilePopup(){
    QMenu popup(this);
    StyleWebComPopup(popup);
    const QString display=privateMode_?QStringLiteral("Private session"):Q(profileName_);
    auto* card=AddWebComProfileCard(&popup,display,
        privateMode_?QStringLiteral("Incognito  |  Not saved"):QStringLiteral("Local profile  |  On this device"));
    connect(card,&QPushButton::clicked,this,[this,&popup]{popup.close();showProfiles();});
    AddWebComSection(&popup,"Profile options");
    auto* passwords=popup.addAction("Passwords and autofill");
    auto* settings=popup.addAction("Customize profile settings");
    AddWebComSection(&popup,"Other WebCom profiles");
    QMap<QAction*,std::string> profiles;
    if(!privateMode_)for(const auto& profile:state_.profiles){
        if(profile.name==profileName_)continue;
        auto* action=popup.addAction(Q(profile.name));
        action->setIcon(ProfileAvatarIcon(Q(profile.name)));
        profiles.insert(action,profile.name);
    }
    if(profiles.isEmpty()){auto* empty=popup.addAction("No other profiles yet");empty->setEnabled(false);}
    AddWebComSection(&popup,"Profiles and privacy");
    auto* add=popup.addAction("Add WebCom profile");add->setEnabled(!privateMode_&&state_.profiles.size()<32);
    auto* privateAction=popup.addAction("Open private window");
    auto* manage=popup.addAction("Manage profiles");
    auto* backup=popup.addAction("Export profile backup");backup->setEnabled(!privateMode_);
    auto* restore=popup.addAction("Restore profile backup");restore->setEnabled(!privateMode_);
    const QPoint anchor=toolbar_->mapToGlobal(QPoint(toolbar_->width()-popup.sizeHint().width(),toolbar_->height()));
    QAction* selected=popup.exec(anchor);
    if(!selected)return;
    if(profiles.contains(selected)){switchProfile(profiles.value(selected));return;}
    if(selected==passwords){navigateInternal("webcom:passwords");return;}
    if(selected==settings){showSettings();return;}
    if(selected==privateAction){openPrivateWindow();return;}
    if(selected==manage){showProfiles();return;}
    if(selected==backup){exportProfileBackup(false);return;}
    if(selected==restore){restoreProfileBackup();return;}
    if(selected==add){
        bool ok=false;
        const QString displayName=QInputDialog::getText(this,"Add WebCom profile","Profile name",
            QLineEdit::Normal,{},&ok).trimmed();
        if(!ok)return;
        const std::string key=S(displayName);
        if(!IsValidProfileName(key)||std::any_of(state_.profiles.begin(),state_.profiles.end(),
            [&](const SavedProfile& profile){return Q(profile.name).compare(displayName,Qt::CaseInsensitive)==0;})){
            QMessageBox::warning(this,"Add profile","Choose a unique valid profile name.");return;
        }
        state_.profiles.push_back({key});
        std::string error;
        if(!SaveState(root_,state_,&error)){
            state_.profiles.pop_back();
            QMessageBox::warning(this,"Add profile",Q(error));return;
        }
        switchProfile(key);
    }
}

void BrowserWindow::connectProfile(){
    connect(runtime_->profile(),&QWebEngineProfile::downloadRequested,this,&BrowserWindow::onDownload);
    refreshBlockerExceptions();loadBundledBlocker();
}
void BrowserWindow::releaseWebEngineViews(){
    // Qt's removeTab() reparents a widget but does not delete its page.
    // Include docked split views and owned DevTools windows in this sweep.
    for(auto* view:findChildren<QWebEngineView*>()){
        if(tabs_){const int idx=tabs_->indexOf(view);if(idx>=0)tabs_->removeTab(idx);}
        delete view;
    }
    for(auto* dock:findChildren<QDockWidget*>())delete dock;
    splitPeer_=nullptr;
}
void BrowserWindow::switchProfile(const std::string& name){
    if(!privateMode_)syncStateFromUi();
    releaseWebEngineViews();
    profileName_=name;state_.active_profile=name;
    if(profileAction_){
        profileAction_->setText(Q(name).left(1).toUpper());
        profileAction_->setIcon(ProfileAvatarIcon(Q(name)));
    }
    runtime_=std::make_unique<ProfileRuntime>(privateMode_?QString():Q(name),appDataPath(),nullptr);connectProfile();reloadProfileData();
    if(privateMode_){workspace_->clear();workspace_->addItem("Private");createTab();return;}
    auto* p=currentSavedProfile();if(!p){state_.profiles.push_back({name});p=&state_.profiles.back();}workspace_->blockSignals(true);workspace_->clear();for(const auto&w:p->workspaces)workspace_->addItem(Q(w.name));workspace_->setCurrentText(Q(p->active_workspace));workspace_->blockSignals(false);verticalTabsAction_->setChecked(p->vertical_tabs);tabs_->setTabPosition(p->vertical_tabs?QTabWidget::West:QTabWidget::North);
    if(p->startup_mode==StartupMode::NewTab){createTab();}else if(p->startup_mode==StartupMode::SpecificPages&&!p->startup_pages.empty()){for(const auto&u:p->startup_pages)createTab(Q(u),false);tabs_->setCurrentIndex(0);}else{for(const auto&t:p->tabs){auto*v=createTab(Q(t.url),false);v->setProperty("workspace",Q(t.workspace));v->setProperty("pinned",t.pinned);v->setProperty("keepAwake",t.keep_awake);v->setProperty("group",Q(t.group));}if(tabs_->count()==0)createTab();tabs_->setCurrentIndex(static_cast<int>(std::min(p->active_tab,static_cast<std::size_t>(tabs_->count()-1))));}
    applyWorkspaceVisibility();updateChrome();saveState();
}
void BrowserWindow::reloadProfileData(){if(privateMode_)return;history_=webcom::linuxhost::LoadHistoryFile(root_,profileName_);bookmarks_=LoadBookmarks(root_,profileName_);explicitBookmarkFolders_=LoadBookmarkFolders(root_,profileName_);recentlyClosed_=LoadRecentlyClosed(root_,profileName_);sessions_=LoadNamedSessions(root_,profileName_);searchPrefs_=LoadSearchPreferences(root_,profileName_);homePrefs_=LoadHomePreferences(root_,profileName_);omnibox_->setPlaceholderText("Search "+Q(SearchProviderDisplayName(searchPrefs_))+" or type a URL");}

QWebEngineView* BrowserWindow::createTab(const QString& address,bool select){
    auto* view=new QWebEngineView;auto* page=new BrowserPage(runtime_->profile(),this,view);view->setPage(page);view->setProperty("workspace",privateMode_?"Private":workspace_->currentText());view->setProperty("internalUrl",QString());
    const int index=tabs_->addTab(view,"New Tab");if(select)tabs_->setCurrentIndex(index);
    connect(view,&QWebEngineView::titleChanged,this,[this,view](const QString&t){const int i=tabs_->indexOf(view);if(i>=0){const auto title=t.isEmpty()?QStringLiteral("New Tab"):t.left(42);tabs_->setTabText(i,(view->property("pinned").toBool()?QStringLiteral("📌 "):QString())+title);}if(view==currentView())setWindowTitle((t.isEmpty()?"WebCom":t)+" — WebCom");});
    connect(view,&QWebEngineView::urlChanged,this,[this,view](const QUrl&u){if(u.scheme()=="http"||u.scheme()=="https"){view->setProperty("internalUrl",QString());if(view==currentView())omnibox_->setText(u.toString());}updateChrome();});
    connect(view,&QWebEngineView::loadFinished,this,[this,view](bool ok){if(ok)recordHistory(view);});
    if(address.startsWith("webcom:")){if(select)navigateInternal(address);else{tabs_->setCurrentWidget(view);navigateInternal(address);}}else view->load(QUrl(address));
    applyWorkspaceVisibility();return view;
}
void BrowserWindow::navigate(QString input){input=input.trimmed();if(input.startsWith("webcom:")){navigateInternal(input);return;}const auto r=ResolveAddress(S(input),SearchProviderTemplate(searchPrefs_));if(!r.allowed){QMessageBox::warning(this,"WebCom",Q(r.error));return;}if(auto*v=currentView())v->load(QUrl(Q(r.url)));}
void BrowserWindow::navigateInternal(const QString& route){
    if(route.startsWith("webcom:action")){QUrl u(route);QUrlQuery q(u);const auto action=q.queryItemValue("do");if(action=="bookmark-current")addBookmark();else if(action=="bookmark-manager")showBookmarkManager();else if(action=="bookmark-import")importBookmarks();else if(action=="bookmark-export")exportBookmarks();else if(action=="history-manager")showHistoryManager();else if(action=="history-clear"){
            if(!privateMode_ && QMessageBox::question(this,"Clear browsing history",
                "Permanently delete the saved history for this profile?",
                QMessageBox::Yes|QMessageBox::No,QMessageBox::No)==QMessageBox::Yes){
                history_.clear();saveHistory();showHistory();
            }
        }else if(action=="recent-clear"){
            if(!privateMode_ && QMessageBox::question(this,"Clear Recently Closed",
                "Permanently delete the Recently Closed list for this profile?",
                QMessageBox::Yes|QMessageBox::No,QMessageBox::No)==QMessageBox::Yes){
                recentlyClosed_.clear();SaveRecentlyClosed(root_,profileName_,recentlyClosed_);showHistory();
            }
        }else if(action=="new-workspace")addWorkspace();else if(action=="save-session")saveSession();else if(action=="privacy-clear")clearBrowsingData();else if(action=="extensions-install")installExtension();else if(action=="profile-backup")exportProfileBackup(false);else if(action=="update-check")checkForUpdates();else if(action=="default-browser")makeDefaultBrowser();else if(action=="diagnostics-export")exportRecoveryReport();else if(action=="start-browsing")navigateInternal("webcom:newtab");else if(action=="open-diagnostics")showDiagnostics();else if(action=="open-recovery")showRecovery();return;}
    auto*v=currentView();if(!v)v=createTab(route,true);v->setProperty("internalUrl",route);
    if(auto* page=static_cast<BrowserPage*>(v->page()))page->loadTrustedInternalHtml(internalHtml(route));omnibox_->setText(route);updateChrome();
}

QString BrowserWindow::esc(const QString& text) const{
    auto escaped=text.toHtmlEscaped();
    // Qt HTML escaping does not consistently cover single-quoted attributes.
    escaped.replace(QLatin1Char('\''),QStringLiteral("&#39;"));
    return escaped;
}
QString BrowserWindow::pageShell(const QString& title,const QString& body) const{return "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><meta http-equiv=Content-Security-Policy content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; object-src 'none'; base-uri 'none'\"><style>body{font:15px system-ui;background:#17191d;color:#f3f4f6;margin:0;padding:38px}main{max-width:980px;margin:auto}h1{font-size:28px}a{color:#77aaff;text-decoration:none}.card{background:#22262d;border:1px solid #343943;border-radius:14px;padding:16px;margin:12px 0}.muted{color:#aab0bb}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}.pill{display:inline-block;background:#2c313a;padding:8px 11px;border-radius:10px;margin:4px}</style><main><h1>"+esc(title)+"</h1>"+body+"</main>";}
QString BrowserWindow::internalHtml(const QString& route){
    if(route=="webcom:newtab"){QString body="<p class=muted>"+esc(Q(SearchProviderDisplayName(searchPrefs_)))+" search • "+esc(QString::fromStdString(profileName_))+" profile</p><div class=grid>";for(const auto&x:homePrefs_.shortcuts)body+="<div class=card><a href='"+esc(Q(x.url))+"'><b>"+esc(Q(x.title))+"</b></a><div class=muted>Shortcut</div></div>";if(homePrefs_.shortcuts.empty())for(const auto&b:bookmarks_)body+="<div class=card><a href='"+esc(Q(b.url))+"'><b>"+esc(Q(b.title))+"</b></a><div class=muted>"+esc(Q(b.url))+"</div></div>";body+="</div><p><a class=pill href='webcom:history'>History</a><a class=pill href='webcom:downloads'>Downloads</a><a class=pill href='webcom:bookmarks'>Bookmarks</a><a class=pill href='webcom:sessions'>Sessions</a></p>";return pageShell("New Tab",body);}
    if(route=="webcom:history"){QString b="<p><a class=pill href='webcom:action?do=history-manager'>Open history manager</a><a href='webcom:action?do=history-clear'>Clear all history</a> · <a href='webcom:action?do=recent-clear'>Clear Recently Closed</a></p><h2>Recent history</h2>";int shown=0;for(const auto&h:history_){if(shown++>=12)break;b+="<div class=card><a href='"+esc(QString::fromStdWString(h.url))+"'>"+esc(QString::fromStdWString(h.title))+"</a><div class=muted>"+esc(QString::fromStdWString(h.url))+"</div></div>";}b+="<h2>Recently Closed</h2>";shown=0;for(const auto&r:recentlyClosed_){if(shown++>=8)break;b+="<div class=card><a href='"+esc(Q(r.url))+"'>"+esc(Q(r.title))+"</a></div>";}return pageShell("History",b);}
    if(route=="webcom:bookmarks"){QString b="<p><a class=pill href='webcom:action?do=bookmark-manager'>Open bookmark manager</a><a class=pill href='webcom:action?do=bookmark-import'>Import HTML</a><a class=pill href='webcom:action?do=bookmark-export'>Export HTML</a><a class=pill href='webcom:action?do=bookmark-current'>Bookmark current page</a></p>";for(const auto&m:bookmarks_)b+="<div class=card><a href='"+esc(Q(m.url))+"'><b>"+esc(Q(m.title))+"</b></a><div class=muted>"+esc(Q(m.folder.empty()?std::string("Bookmarks bar"):m.folder))+"</div></div>";return pageShell("Bookmarks",b);}
    if(route=="webcom:downloads"){QString b;for(const auto&d:downloads_)b+="<div class=card><b>"+esc(QFileInfo(d.path).fileName())+"</b><div class=muted>"+esc(d.state)+" · "+esc(d.path)+"</div></div>";if(b.isEmpty())b="<p class=muted>No downloads in this session.</p>";return pageShell("Downloads",b);}
    if(route=="webcom:sessions"){QString b="<p><a href='webcom:action?do=save-session'>Save current session</a></p>";for(int i=0;i<(int)sessions_.size();++i)b+="<div class=card><b>"+esc(Q(sessions_[i].name))+"</b><div class=muted>"+QString::number(sessions_[i].tabs.size())+" tabs</div></div>";return pageShell("Saved Sessions",b);}
    if(route=="webcom:extensions"){QString b="<p><a href='webcom:action?do=extensions-install'>Install unpacked/ZIP Manifest V3 extension</a></p>";auto* mgr=runtime_->profile()->extensionManager();for(const auto&e:mgr->extensions())b+="<div class=card><b>"+esc(e.name())+"</b><div class=muted>"+esc(e.id())+" · "+(e.isEnabled()?"Enabled":"Disabled")+"</div></div>";return pageShell("Extensions",b);}
    if(route=="webcom:privacy")return pageShell("Privacy Manager","<div class=card><b>Clear browsing data</b><p class=muted>History ranges use the shared WebCom v3 model. Qt WebEngine exposes cookies/cache clearing at profile scope; downloaded files and bookmarks are never deleted.</p><p><a href='webcom:action?do=privacy-clear'>Choose data to clear…</a></p></div><div class=card><b>Ad blocker</b><p>Use the WebCom menu to pause/resume blocking for the current site.</p></div>");
    if(route=="webcom:passwords")return pageShell("Passwords & Autofill","<div class=card><p>Linux uses the Chromium profile owned by Qt WebEngine. WebCom does not read, list, export or display password values. Password/autofill storage remains engine-owned.</p></div>");
    if(route=="webcom:settings"){const auto desktop=webcom::linuxhost::QueryDefaultBrowser();return pageShell("Settings","<div class=card><b>Search engine</b><p>"+esc(Q(SearchProviderDisplayName(searchPrefs_)))+"</p></div><div class=card><b>Profile</b><p>"+esc(Q(profileName_))+"</p></div><div class=card><b>Tabs</b><p>Vertical tabs: "+QString(verticalTabsAction_->isChecked()?"On":"Off")+"</p></div><div class=card><b>Default browser</b><p>"+esc(desktop.detail)+"</p><p><a href='webcom:action?do=default-browser'>Make WebCom default…</a></p></div>");}
    if(route=="webcom:profiles"){QString b;for(const auto&p:state_.profiles)b+="<div class=card><b>"+esc(Q(p.name))+"</b><div class=muted>"+QString::number(p.tabs.size())+" saved tabs</div></div>";return pageShell("Profiles",b);}
    if(route=="webcom:welcome"){const auto desktop=webcom::linuxhost::QueryDefaultBrowser();const auto* p=currentSavedProfile();const auto workspaceCount=p?p->workspaces.size():0;const auto progress=BuildOnboardingProgress(desktop.is_default,bookmarks_.size(),workspaceCount,updateEndpointConfigured());auto step=[&](bool done,const QString& title,const QString& detail,const QString& action,const QString& label){return "<div class=card><b>"+QString(done?"✓ ":"○ ")+esc(title)+"</b><p class=muted>"+esc(detail)+"</p>"+(action.isEmpty()?QString():"<p><a class=pill href='webcom:action?do="+action+"'>"+esc(label)+"</a></p>")+"</div>";};QString body="<p class=muted>"+QString::number(progress.completed)+" of "+QString::number(progress.total)+" setup steps complete. Every action is explicit and stays under your desktop/profile control.</p>";body+=step(progress.default_browser,"Default browser",desktop.detail,"default-browser","Set up");body+=step(progress.bookmarks_ready,"Bookmarks",progress.bookmarks_ready?"At least one bookmark is saved.":"Import a standard bookmarks HTML file from Chrome, Edge, Firefox or another browser.",progress.bookmarks_ready?"bookmark-manager":"bookmark-import",progress.bookmarks_ready?"Manage":"Import bookmarks");body+=step(progress.workspaces_ready,"Workspaces",progress.workspaces_ready?"More than one workspace is ready.":"Separate work, personal or project tabs.","new-workspace","Create workspace");body+=step(progress.updates_ready,"Update checks",progress.updates_ready?"A Linux Stable HTTPS endpoint is configured.":"No Linux Stable update endpoint is configured yet.",progress.updates_ready?"update-check":QString(),progress.updates_ready?"Check now":QString());body+="<p><a class=pill href='webcom:action?do=start-browsing'>Start browsing</a><a class=pill href='webcom:action?do=open-diagnostics'>Diagnostics</a></p>";return pageShell("Welcome to WebCom",body);}
    if(route=="webcom:recovery"){QString body="<div class=card><b>Previous session</b><p>"+QString(previousRuntimeUnclean_?"WebCom detected that the previous Linux process did not record a clean shutdown.":"No unclean previous session is currently detected.")+"</p><p class=muted>"+QString(stateRecovered_?"The portable state loader also recovered profile metadata from its validated recovery generation.":"The current profile metadata passed normal validation.")+"</p></div><div class=card><b>Privacy-safe diagnostics</b><p class=muted>The bounded runtime log redacts HTTP, HTTPS and file URLs and is never uploaded automatically.</p><p><a href='webcom:action?do=diagnostics-export'>Export recovery report…</a> · <a href='webcom:action?do=open-diagnostics'>Open diagnostics</a></p></div>";return pageShell("Recovery & Reliability",body);}
    if(route=="webcom:about"){const auto desktop=webcom::linuxhost::QueryDefaultBrowser();return pageShell("About WebCom","<div class=card><b>WebCom for Linux</b><p>Linux native C++20 host • Qt 6.11+ WebEngine • Chromium-class multi-process renderer.</p><p>Windows and Linux share compatible browser-state and feature models.</p><p>Default browser: "+esc(desktop.is_default?QStringLiteral("WebCom"):desktop.current_desktop)+"</p></div>");}
    if(route=="webcom:updates")return pageShell("Updates","<div class=card><b>Linux Stable channel</b><p>WebCom checks a Linux-specific HTTPS manifest, verifies package byte count and SHA-256, and never installs or elevates automatically.</p><p><a href='webcom:action?do=update-check'>Check for updates…</a></p></div>");
    if(route=="webcom:diagnostics"){const auto session=privateMode_?RuntimeSessionState{}:LoadRuntimeSessionState(root_);QString body="<div class=card><p>Profile: "+esc(Q(profileName_))+"</p><p>Data root: "+esc(appDataPath())+"</p><p>Tabs: "+QString::number(tabs_->count())+"</p><p>Runtime sequence: "+QString::number(session.sequence)+"</p><p>Previous session unclean: "+QString(previousRuntimeUnclean_?"Yes":"No")+"</p><p>State recovery generation used: "+QString(stateRecovered_?"Yes":"No")+"</p></div><div class=card><b>Local support evidence</b><p class=muted>No automatic upload. Runtime-log URL values are redacted before storage.</p><p><a href='webcom:action?do=diagnostics-export'>Export recovery report…</a></p></div>";return pageShell("Diagnostics",body);}
    return pageShell("WebCom", "<p class=muted>Unknown internal page.</p>");
}

void BrowserWindow::closeTab(int index){if(index<0||index>=tabs_->count())return;auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(index));if(v&&!privateMode_){const auto u=v->property("internalUrl").toString().isEmpty()?v->url().toString():v->property("internalUrl").toString();if(u.startsWith("http")){RecentlyClosedEntry e{S(u),S(v->title()),S(v->property("workspace").toString()),S(v->property("group").toString()),v->property("pinned").toBool(),v->property("keepAwake").toBool(),NowMs()};AddRecentlyClosed(recentlyClosed_,std::move(e));SaveRecentlyClosed(root_,profileName_,recentlyClosed_);}}tabs_->removeTab(index);delete v;if(tabs_->count()==0)createTab();saveState();}
void BrowserWindow::onCurrentTabChanged(int){updateChrome();}
void BrowserWindow::updateChrome(){auto*v=currentView();if(!v)return;const auto internal=v->property("internalUrl").toString();omnibox_->setText(internal.isEmpty()?v->url().toString():internal);}
void BrowserWindow::recordHistory(QWebEngineView* view){if(privateMode_||!view||!view->property("internalUrl").toString().isEmpty())return;const auto u=view->url();if(u.scheme()!="http"&&u.scheme()!="https")return;const auto now=NowMs();HistoryRecord r{W(u.toString()),W(view->title().isEmpty()?u.toString():view->title()),now};if(!history_.empty()&&history_.front().url==r.url&&now-history_.front().visited_ms<2000)history_.front()=r;else history_.insert(history_.begin(),r);if(history_.size()>500)history_.resize(500);saveHistory();}
void BrowserWindow::saveHistory(){if(!privateMode_)webcom::linuxhost::SaveHistoryFile(root_,profileName_,history_);}
void BrowserWindow::syncStateFromUi(){if(privateMode_)return;auto*p=currentSavedProfile();if(!p)return;p->tabs.clear();p->active_tab=std::max(0,tabs_->currentIndex());p->vertical_tabs=tabs_->tabPosition()==QTabWidget::West;p->active_workspace=S(workspace_->currentText());for(int i=0;i<tabs_->count();++i){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(!v)continue;QString u=v->property("internalUrl").toString();if(u.isEmpty())u=v->url().toString();p->tabs.push_back({S(u),S(v->title()),v->property("pinned").toBool(),v->property("keepAwake").toBool(),S(v->property("group").toString()),S(v->property("workspace").toString())});}}
void BrowserWindow::saveState(){if(privateMode_)return;syncStateFromUi();std::string err;if(!SaveState(root_,state_,&err))statusBar()->showMessage("Could not save state: "+Q(err),8000);}
void BrowserWindow::recordCleanShutdown(){if(privateMode_||cleanShutdownRecorded_||!runtimeSessionStarted_)return;std::string error;if(EndRuntimeSession(root_,QCoreApplication::applicationVersion().toStdString(),&error))cleanShutdownRecorded_=true;else if(statusBar())statusBar()->showMessage("Could not record clean shutdown: "+Q(error),6000);}
void BrowserWindow::closeEvent(QCloseEvent* e){saveState();QMainWindow::closeEvent(e);if(e->isAccepted())recordCleanShutdown();}

void BrowserWindow::focusOmnibox(){omnibox_->setFocus(Qt::ShortcutFocusReason);omnibox_->selectAll();}

void BrowserWindow::showTabSearch(){
    if(tabs_->count()==0)return;
    QDialog dialog(this);dialog.setWindowTitle("Search tabs");dialog.resize(560,420);auto* layout=new QVBoxLayout(&dialog);auto* search=new QLineEdit(&dialog);search->setPlaceholderText("Search open tabs by title, URL or workspace");auto* list=new QListWidget(&dialog);layout->addWidget(search);layout->addWidget(list,1);
    struct Candidate{int index;QString title;QString url;QString workspace;};QVector<Candidate> candidates;for(int i=0;i<tabs_->count();++i){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(!v)continue;QString url=v->property("internalUrl").toString();if(url.isEmpty())url=v->url().toString();candidates.push_back({i,tabs_->tabText(i),url,v->property("workspace").toString()});}
    auto refill=[&]{const auto q=search->text().trimmed();list->clear();for(const auto&c:candidates){const auto hay=(c.title+"\n"+c.url+"\n"+c.workspace);if(!q.isEmpty()&&!hay.contains(q,Qt::CaseInsensitive))continue;auto* item=new QListWidgetItem(c.title+"\n"+c.url,list);item->setData(Qt::UserRole,c.index);item->setToolTip("Workspace: "+c.workspace);}if(list->count())list->setCurrentRow(0);};
    connect(search,&QLineEdit::textChanged,&dialog,[&](const QString&){refill();});connect(search,&QLineEdit::returnPressed,&dialog,[&]{if(auto*item=list->currentItem()){tabs_->setCurrentIndex(item->data(Qt::UserRole).toInt());dialog.accept();}});connect(list,&QListWidget::itemActivated,&dialog,[&](QListWidgetItem*item){tabs_->setCurrentIndex(item->data(Qt::UserRole).toInt());dialog.accept();});refill();search->setFocus();dialog.exec();
}

void BrowserWindow::reopenClosedTab(){
    if(privateMode_||recentlyClosed_.empty()){statusBar()->showMessage("No recently closed tab to reopen.",2500);return;}
    auto entry=recentlyClosed_.front();recentlyClosed_.erase(recentlyClosed_.begin());SaveRecentlyClosed(root_,profileName_,recentlyClosed_);auto*v=createTab(Q(entry.url),true);v->setProperty("workspace",Q(entry.workspace));v->setProperty("group",Q(entry.group));v->setProperty("pinned",entry.pinned);v->setProperty("keepAwake",entry.keep_awake);applyWorkspaceVisibility();saveState();
}

void BrowserWindow::duplicateTab(int index){if(index<0)index=tabs_->currentIndex();if(index<0||index>=tabs_->count())return;auto*source=qobject_cast<QWebEngineView*>(tabs_->widget(index));if(!source)return;QString url=source->property("internalUrl").toString();if(url.isEmpty())url=source->url().toString();auto*v=createTab(url,true);v->setProperty("workspace",source->property("workspace"));v->setProperty("group",source->property("group"));v->setProperty("pinned",source->property("pinned"));v->setProperty("keepAwake",source->property("keepAwake"));saveState();}
void BrowserWindow::togglePinTab(int index){if(index<0)index=tabs_->currentIndex();if(index<0||index>=tabs_->count())return;auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(index));if(!v)return;const bool pinned=!v->property("pinned").toBool();v->setProperty("pinned",pinned);QString title=v->title().isEmpty()?QStringLiteral("New Tab"):v->title().left(42);tabs_->setTabText(index,(pinned?QStringLiteral("📌 "):QString())+title);saveState();}
void BrowserWindow::toggleKeepAwakeTab(int index){if(index<0)index=tabs_->currentIndex();if(index<0||index>=tabs_->count())return;auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(index));if(!v)return;v->setProperty("keepAwake",!v->property("keepAwake").toBool());saveState();}
void BrowserWindow::toggleMuteTab(int index){if(index<0)index=tabs_->currentIndex();if(index<0||index>=tabs_->count())return;auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(index));if(!v)return;v->page()->setAudioMuted(!v->page()->isAudioMuted());}
void BrowserWindow::moveTabToWorkspace(int index,const QString& target){if(index<0||index>=tabs_->count()||target.isEmpty())return;auto*v=tabs_->widget(index);v->setProperty("workspace",target);workspace_->setCurrentText(target);applyWorkspaceVisibility();saveState();}
void BrowserWindow::closeOtherTabs(int index){if(index<0||index>=tabs_->count())return;for(int i=tabs_->count()-1;i>=0;--i)if(i!=index){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(v&&v->property("pinned").toBool())continue;closeTab(i);}tabs_->setCurrentIndex(std::min(index,tabs_->count()-1));}
void BrowserWindow::closeTabsToRight(int index){if(index<0||index>=tabs_->count())return;for(int i=tabs_->count()-1;i>index;--i){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(v&&v->property("pinned").toBool())continue;closeTab(i);}}

void BrowserWindow::showTabContextMenu(const QPoint& pos){
    const int index=tabs_->tabBar()->tabAt(pos);if(index<0)return;auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(index));if(!v)return;QMenu menu(this);auto*activate=menu.addAction("Switch to tab");auto*duplicate=menu.addAction("Duplicate tab");auto*pin=menu.addAction(v->property("pinned").toBool()?"Unpin tab":"Pin tab");auto*awake=menu.addAction(v->property("keepAwake").toBool()?"Allow tab to sleep":"Keep tab awake");auto*mute=menu.addAction(v->page()->isAudioMuted()?"Unmute tab":"Mute tab");menu.addSeparator();auto*move=menu.addMenu("Move to workspace");if(auto*p=currentSavedProfile())for(const auto&w:p->workspaces){auto*a=move->addAction(Q(w.name));a->setCheckable(true);a->setChecked(Q(w.name)==v->property("workspace").toString());connect(a,&QAction::triggered,this,[this,index,name=Q(w.name)]{moveTabToWorkspace(index,name);});}menu.addSeparator();auto*others=menu.addAction("Close other tabs");auto*right=menu.addAction("Close tabs to the right");auto*close=menu.addAction("Close tab");auto*chosen=menu.exec(tabs_->tabBar()->mapToGlobal(pos));if(!chosen)return;if(chosen==activate)tabs_->setCurrentIndex(index);else if(chosen==duplicate)duplicateTab(index);else if(chosen==pin)togglePinTab(index);else if(chosen==awake)toggleKeepAwakeTab(index);else if(chosen==mute)toggleMuteTab(index);else if(chosen==others)closeOtherTabs(index);else if(chosen==right)closeTabsToRight(index);else if(chosen==close)closeTab(index);
}

void BrowserWindow::findInPage(){auto*v=currentView();if(!v)return;bool ok=false;const auto query=QInputDialog::getText(this,"Find in page","Find",QLineEdit::Normal,{},&ok);if(!ok)return;v->page()->findText(query);}
void BrowserWindow::zoomIn(){if(auto*v=currentView())v->setZoomFactor(std::min(5.0,v->zoomFactor()+0.1));}
void BrowserWindow::zoomOut(){if(auto*v=currentView())v->setZoomFactor(std::max(0.25,v->zoomFactor()-0.1));}
void BrowserWindow::zoomReset(){if(auto*v=currentView())v->setZoomFactor(1.0);}
void BrowserWindow::savePagePdf(){
    auto* view = currentView();
    if (!view || !view->page()) return;
    QString path = QFileDialog::getSaveFileName(this, "Save page as PDF", "webcom-page.pdf", "PDF document (*.pdf)");
    if (path.isEmpty()) return;
    if (!path.endsWith(".pdf", Qt::CaseInsensitive)) path += ".pdf";
    // The filename-based printToPdf API writes directly to the selected path.
    // Render into memory first; only a complete PDF may replace the old file.
    const QPointer<BrowserWindow> safeWindow(this);
    const QPointer<QWebEnginePage> safePage(view->page());
    view->page()->printToPdf([safeWindow, safePage, path](const QByteArray& pdf) {
        if (!safeWindow || !safePage) return; // The tab/profile may have closed.
        if (!pdf.startsWith("%PDF-") || pdf.size() < 8) {
            QMessageBox::warning(safeWindow, "Export PDF", "The page could not be rendered as a PDF. The previous file was not changed.");
            return;
        }
        QString error;
        if (!webcom::linuxhost::SaveUserExportAtomically(path, pdf, &error)) {
            QMessageBox::warning(safeWindow, "Export PDF", "The PDF could not be saved: " + error);
            return;
        }
        safeWindow->statusBar()->showMessage("PDF saved", 4000);
    });
}

void BrowserWindow::applyWorkspaceVisibility(){const auto active=workspace_->currentText();for(int i=0;i<tabs_->count();++i){auto*v=tabs_->widget(i);tabs_->tabBar()->setTabVisible(i,v->property("workspace").toString()==active||privateMode_);}for(int i=0;i<tabs_->count();++i)if(tabs_->tabBar()->isTabVisible(i)){if(!tabs_->tabBar()->isTabVisible(tabs_->currentIndex()))tabs_->setCurrentIndex(i);break;}}
void BrowserWindow::addWorkspace(){if(privateMode_)return;bool ok=false;auto name=QInputDialog::getText(this,"New workspace","Workspace name",QLineEdit::Normal,{},&ok).trimmed();if(!ok||name.isEmpty())return;auto*p=currentSavedProfile();if(!p)return;for(const auto&w:p->workspaces)if(Q(w.name).compare(name,Qt::CaseInsensitive)==0)return;p->workspaces.push_back({S(name),0});workspace_->addItem(name);workspace_->setCurrentText(name);saveState();}
void BrowserWindow::toggleVerticalTabs(){const bool vertical=verticalTabsAction_->isChecked();tabs_->setTabPosition(vertical?QTabWidget::West:QTabWidget::North);saveState();}
void BrowserWindow::closeDuplicateTabs(){QSet<QString> seen;for(int i=tabs_->count()-1;i>=0;--i){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(!v||v->property("pinned").toBool())continue;const auto u=v->url().toString();if(u.isEmpty()||u=="about:blank")continue;if(seen.contains(u))closeTab(i);else seen.insert(u);}}
void BrowserWindow::sleepOtherTabs(){auto*active=currentView();for(int i=0;i<tabs_->count();++i){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(v&&v!=active&&!v->property("keepAwake").toBool())v->page()->setLifecycleState(QWebEnginePage::LifecycleState::Frozen);}statusBar()->showMessage("Other eligible tabs were frozen.",4000);}

void BrowserWindow::addHomeShortcut(){auto*v=currentView();if(!v||privateMode_)return;const auto u=v->url();if(u.scheme()!="http"&&u.scheme()!="https")return;std::string err;if(!AddHomeShortcut(homePrefs_,{S(v->title().isEmpty()?u.toString():v->title()),S(u.toString())},&err)){QMessageBox::warning(this,"New Tab",Q(err));return;}if(!SaveHomePreferences(root_,profileName_,homePrefs_,&err))QMessageBox::warning(this,"New Tab",Q(err));else statusBar()->showMessage("Added to New Tab",2500);}
void BrowserWindow::siteInfo(){auto*v=currentView();if(!v)return;const auto u=v->url();QString message;if(u.scheme()=="https")message="Secure HTTPS connection\nHost: "+u.host()+"\n\nCertificate validation is enforced by Chromium/Qt WebEngine.";else if(u.scheme()=="http")message="Not secure: HTTP\nHost: "+u.host();else message="WebCom internal/local page";QMessageBox::information(this,"Site information",message);}
void BrowserWindow::openSplitView(){auto*v=currentView();if(!v)return;auto*dock=new QDockWidget("Split view",this);dock->setAttribute(Qt::WA_DeleteOnClose);auto*peer=new QWebEngineView(dock);peer->setPage(new BrowserPage(runtime_->profile(),this,peer));peer->load(v->url());dock->setWidget(peer);splitPeer_=peer;addDockWidget(Qt::RightDockWidgetArea,dock);dock->setFloating(false);dock->show();}

void BrowserWindow::addBookmark(){if(privateMode_)return;auto*v=currentView();if(!v||v->url().scheme().startsWith("webcom"))return;Bookmark b{S(v->title().isEmpty()?v->url().toString():v->title()),S(v->url().toString()),{}};auto it=std::find_if(bookmarks_.begin(),bookmarks_.end(),[&](const auto&x){return x.url==b.url;});if(it==bookmarks_.end())bookmarks_.push_back(std::move(b));std::string err;if(!SaveBookmarks(root_,profileName_,bookmarks_,&err))QMessageBox::warning(this,"Bookmarks",Q(err));else statusBar()->showMessage("Bookmarked",2500);}
void BrowserWindow::importBookmarks(){
    if(privateMode_){QMessageBox::information(this,"Bookmarks","Bookmark import is available in a normal profile window.");return;}
    const auto file=QFileDialog::getOpenFileName(this,"Import bookmarks",QString(),"Bookmark HTML (*.html *.htm);;All files (*)");if(file.isEmpty())return;
    std::vector<Bookmark> imported;std::string error;if(!ImportBookmarksHtml(file.toStdString(),imported,&error)){QMessageBox::warning(this,"Import bookmarks",Q(error));return;}
    auto next=bookmarks_;const auto added=MergeImportedBookmarks(next,imported,100);if(!SaveBookmarks(root_,profileName_,next,&error)){QMessageBox::warning(this,"Import bookmarks",Q(error));return;}bookmarks_=std::move(next);statusBar()->showMessage(QString("Imported %1 new bookmark%2.").arg(added).arg(added==1?"":"s"),4000);
}

void BrowserWindow::exportBookmarks(){
    if(privateMode_)return;auto file=QFileDialog::getSaveFileName(this,"Export bookmarks","WebCom-bookmarks.html","Bookmark HTML (*.html)");if(file.isEmpty())return;if(!file.endsWith(".html",Qt::CaseInsensitive)&&!file.endsWith(".htm",Qt::CaseInsensitive))file+=".html";std::string error;if(!ExportBookmarksHtml(file.toStdString(),bookmarks_,&error))QMessageBox::warning(this,"Export bookmarks",Q(error));else statusBar()->showMessage("Bookmarks exported.",3000);
}

void BrowserWindow::showBookmarkManager(){
    if(privateMode_){QMessageBox::information(this,"Bookmarks","Private windows do not modify saved bookmarks.");return;}
    QDialog dialog(this);dialog.setWindowTitle("Bookmark Manager — WebCom");dialog.resize(760,540);auto* layout=new QVBoxLayout(&dialog);auto* search=new QLineEdit(&dialog);search->setPlaceholderText("Search title, URL or folder");auto* list=new QListWidget(&dialog);list->setAlternatingRowColors(true);layout->addWidget(search);layout->addWidget(list,1);
    auto* row=new QHBoxLayout;auto button=[&](const QString& text){auto*b=new QPushButton(text,&dialog);row->addWidget(b);return b;};auto* open=button("Open");auto* edit=button("Edit");auto* move=button("Move");auto* del=button("Delete");row->addStretch();auto* newFolder=button("New folder");auto* renameFolder=button("Rename folder");auto* removeFolder=button("Remove empty folder");layout->addLayout(row);auto* row2=new QHBoxLayout;auto* import= new QPushButton("Import HTML…",&dialog);auto* exportB=new QPushButton("Export HTML…",&dialog);auto* close=new QPushButton("Close",&dialog);row2->addWidget(import);row2->addWidget(exportB);row2->addStretch();row2->addWidget(close);layout->addLayout(row2);
    auto selectedIndex=[&]()->int{auto*item=list->currentItem();return item?item->data(Qt::UserRole).toInt():-1;};
    auto refill=[&]{const auto query=search->text().trimmed();list->clear();for(int i=0;i<(int)bookmarks_.size();++i){const auto& b=bookmarks_[i];const auto title=Q(b.title),url=Q(b.url),folder=Q(b.folder.empty()?std::string("Bookmarks bar"):b.folder);if(!query.isEmpty()&&!title.contains(query,Qt::CaseInsensitive)&&!url.contains(query,Qt::CaseInsensitive)&&!folder.contains(query,Qt::CaseInsensitive))continue;auto*item=new QListWidgetItem(folder+"  •  "+title+"\n"+url,list);item->setData(Qt::UserRole,i);item->setToolTip(url);}if(list->count())list->setCurrentRow(0);};
    auto saveBookmarksNow=[&](const std::vector<Bookmark>& next)->bool{std::string error;if(!SaveBookmarks(root_,profileName_,next,&error)){QMessageBox::warning(&dialog,"Bookmarks",Q(error));return false;}bookmarks_=next;refill();return true;};
    auto saveFoldersNow=[&](const std::vector<std::string>& next)->bool{std::string error;if(!SaveBookmarkFolders(root_,profileName_,next,&error)){QMessageBox::warning(&dialog,"Bookmark folders",Q(error));return false;}explicitBookmarkFolders_=next;return true;};
    connect(search,&QLineEdit::textChanged,&dialog,[&](const QString&){refill();});connect(close,&QPushButton::clicked,&dialog,&QDialog::accept);
    connect(open,&QPushButton::clicked,&dialog,[&]{const int i=selectedIndex();if(i<0||i>=(int)bookmarks_.size())return;const auto url=Q(bookmarks_[i].url);dialog.accept();navigate(url);});
    connect(list,&QListWidget::itemActivated,&dialog,[&](QListWidgetItem*){open->click();});
    connect(edit,&QPushButton::clicked,&dialog,[&]{const int i=selectedIndex();if(i<0||i>=(int)bookmarks_.size())return;bool ok=false;auto title=QInputDialog::getText(&dialog,"Edit bookmark","Title",QLineEdit::Normal,Q(bookmarks_[i].title),&ok).trimmed();if(!ok||title.isEmpty())return;auto url=QInputDialog::getText(&dialog,"Edit bookmark","URL (HTTP/HTTPS)",QLineEdit::Normal,Q(bookmarks_[i].url),&ok).trimmed();if(!ok||url.isEmpty())return;auto next=bookmarks_;next[i].title=S(title);next[i].url=S(url);saveBookmarksNow(next);});
    connect(del,&QPushButton::clicked,&dialog,[&]{const int i=selectedIndex();if(i<0||i>=(int)bookmarks_.size())return;if(QMessageBox::question(&dialog,"Delete bookmark","Delete ‘"+Q(bookmarks_[i].title)+"’?",QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;auto next=bookmarks_;next.erase(next.begin()+i);saveBookmarksNow(next);});
    connect(move,&QPushButton::clicked,&dialog,[&]{const int i=selectedIndex();if(i<0||i>=(int)bookmarks_.size())return;QStringList options{"Bookmarks bar"};for(const auto&f:BookmarkFolderPaths(bookmarks_,explicitBookmarkFolders_,true))options<<Q(f);bool ok=false;const auto chosen=QInputDialog::getItem(&dialog,"Move bookmark","Folder",options,0,false,&ok);if(!ok)return;auto next=bookmarks_;const auto folder=chosen=="Bookmarks bar"?std::string{}:S(chosen);if(!MoveBookmarkToFolder(next,(std::size_t)i,folder)){QMessageBox::information(&dialog,"Move bookmark","The bookmark is already in that folder or the folder is invalid.");return;}saveBookmarksNow(next);});
    connect(newFolder,&QPushButton::clicked,&dialog,[&]{bool ok=false;const auto name=QInputDialog::getText(&dialog,"New bookmark folder","Folder path (for example Work/Research)",QLineEdit::Normal,{},&ok).trimmed();if(!ok||name.isEmpty())return;auto next=explicitBookmarkFolders_;if(!AddBookmarkFolder(next,S(name))){QMessageBox::warning(&dialog,"Bookmark folder","That folder name is invalid or already exists.");return;}if(saveFoldersNow(next))refill();});
    connect(renameFolder,&QPushButton::clicked,&dialog,[&]{QStringList options;for(const auto&f:BookmarkFolderPaths(bookmarks_,explicitBookmarkFolders_,true))options<<Q(f);if(options.isEmpty()){QMessageBox::information(&dialog,"Rename folder","No bookmark folders exist yet.");return;}bool ok=false;const auto oldName=QInputDialog::getItem(&dialog,"Rename folder","Folder",options,0,false,&ok);if(!ok)return;const auto newName=QInputDialog::getText(&dialog,"Rename folder","New folder path",QLineEdit::Normal,oldName,&ok).trimmed();if(!ok||newName.isEmpty())return;auto nextBookmarks=bookmarks_;auto nextFolders=explicitBookmarkFolders_;if(!RenameBookmarkFolderPath(nextFolders,nextBookmarks,S(oldName),S(newName))){QMessageBox::warning(&dialog,"Rename folder","The new path is invalid, conflicts with another folder, or would move a folder into itself.");return;}std::string error;if(!SaveBookmarks(root_,profileName_,nextBookmarks,&error)||!SaveBookmarkFolders(root_,profileName_,nextFolders,&error)){QMessageBox::warning(&dialog,"Rename folder",Q(error));return;}bookmarks_=std::move(nextBookmarks);explicitBookmarkFolders_=std::move(nextFolders);refill();});
    connect(removeFolder,&QPushButton::clicked,&dialog,[&]{QStringList options;for(const auto&f:explicitBookmarkFolders_)options<<Q(f);if(options.isEmpty()){QMessageBox::information(&dialog,"Remove folder","No explicit empty folders exist.");return;}bool ok=false;const auto chosen=QInputDialog::getItem(&dialog,"Remove empty folder","Folder",options,0,false,&ok);if(!ok)return;auto next=explicitBookmarkFolders_;if(!RemoveBookmarkFolder(next,bookmarks_,S(chosen))){QMessageBox::warning(&dialog,"Remove folder","That folder still contains bookmarks or descendant folders.");return;}if(saveFoldersNow(next))refill();});
    connect(import,&QPushButton::clicked,&dialog,[&]{const auto before=bookmarks_.size();importBookmarks();if(bookmarks_.size()!=before)refill();});connect(exportB,&QPushButton::clicked,&dialog,[&]{exportBookmarks();});
    refill();search->setFocus();dialog.exec();
}

void BrowserWindow::showHistoryManager(){
    if(privateMode_){QMessageBox::information(this,"History","Private windows do not write normal browsing history.");return;}
    QDialog dialog(this);dialog.setWindowTitle("History — WebCom");dialog.resize(820,580);auto* layout=new QVBoxLayout(&dialog);auto* search=new QLineEdit(&dialog);search->setPlaceholderText("Search history by title or URL");auto* pages=new QTabWidget(&dialog);auto* historyPage=new QWidget(pages);auto* historyLayout=new QVBoxLayout(historyPage);auto* historyList=new QListWidget(historyPage);historyList->setAlternatingRowColors(true);historyLayout->addWidget(historyList,1);auto* hrow=new QHBoxLayout;auto hb=[&](const QString&t){auto*b=new QPushButton(t,historyPage);hrow->addWidget(b);return b;};auto* open=hb("Open");auto* del=hb("Delete entry");auto* delVisible=hb("Delete matches");auto* delHost=hb("Delete host");hrow->addStretch();auto* range=new QComboBox(historyPage);range->addItems({"Last hour","Last 24 hours","Last 7 days","Last 4 weeks","All time"});auto* clearRange=new QPushButton("Clear range…",historyPage);hrow->addWidget(range);hrow->addWidget(clearRange);historyLayout->addLayout(hrow);pages->addTab(historyPage,"History");
    auto* recentPage=new QWidget(pages);auto* recentLayout=new QVBoxLayout(recentPage);auto* recentList=new QListWidget(recentPage);recentList->setAlternatingRowColors(true);recentLayout->addWidget(recentList,1);auto* rrow=new QHBoxLayout;auto* reopen=new QPushButton("Reopen",recentPage);auto* removeRecent=new QPushButton("Remove entry",recentPage);auto* clearRecent=new QPushButton("Clear Recently Closed",recentPage);rrow->addWidget(reopen);rrow->addWidget(removeRecent);rrow->addStretch();rrow->addWidget(clearRecent);recentLayout->addLayout(rrow);pages->addTab(recentPage,"Recently Closed");layout->addWidget(search);layout->addWidget(pages,1);auto* close=new QPushButton("Close",&dialog);layout->addWidget(close,0,Qt::AlignRight);
    auto selectedHistory=[&]()->int{auto*item=historyList->currentItem();return item?item->data(Qt::UserRole).toInt():-1;};auto selectedRecent=[&]()->int{auto*item=recentList->currentItem();return item?item->data(Qt::UserRole).toInt():-1;};
    auto refillHistory=[&]{const auto q=search->text().trimmed();historyList->clear();for(int i=0;i<(int)history_.size();++i){const auto&h=history_[i];if(!q.isEmpty()&&!HistoryMatches(h,W(q)))continue;const auto when=QDateTime::fromMSecsSinceEpoch((qint64)h.visited_ms).toString("yyyy-MM-dd  HH:mm");const auto title=QString::fromStdWString(h.title.empty()?h.url:h.title),url=QString::fromStdWString(h.url);auto*item=new QListWidgetItem(title+"\n"+url+"  •  "+when,historyList);item->setData(Qt::UserRole,i);item->setToolTip(url);}if(historyList->count())historyList->setCurrentRow(0);};
    auto refillRecent=[&]{recentList->clear();for(int i=0;i<(int)recentlyClosed_.size();++i){const auto&r=recentlyClosed_[i];const auto when=QDateTime::fromMSecsSinceEpoch((qint64)r.closed_at_ms).toString("yyyy-MM-dd  HH:mm");auto*item=new QListWidgetItem(Q(r.title.empty()?r.url:r.title)+"\n"+Q(r.url)+"  •  "+when,recentList);item->setData(Qt::UserRole,i);item->setToolTip(Q(r.url));}if(recentList->count())recentList->setCurrentRow(0);};
    auto saveRecent=[&]{std::string error;if(!SaveRecentlyClosed(root_,profileName_,recentlyClosed_,&error))QMessageBox::warning(&dialog,"Recently Closed",Q(error));};
    connect(search,&QLineEdit::textChanged,&dialog,[&](const QString&){refillHistory();});connect(close,&QPushButton::clicked,&dialog,&QDialog::accept);
    connect(open,&QPushButton::clicked,&dialog,[&]{const int i=selectedHistory();if(i<0||i>=(int)history_.size())return;const auto url=QString::fromStdWString(history_[i].url);dialog.accept();navigate(url);});connect(historyList,&QListWidget::itemActivated,&dialog,[&](QListWidgetItem*){open->click();});
    connect(del,&QPushButton::clicked,&dialog,[&]{const int i=selectedHistory();if(i<0||i>=(int)history_.size())return;history_.erase(history_.begin()+i);saveHistory();refillHistory();});
    connect(delVisible,&QPushButton::clicked,&dialog,[&]{const auto q=search->text().trimmed();if(q.isEmpty()){QMessageBox::information(&dialog,"Delete matches","Enter a search first so WebCom can show exactly what will be removed.");return;}const auto matches=FilterHistory(history_,W(q));if(matches.empty())return;if(QMessageBox::question(&dialog,"Delete matching history",QString("Delete %1 matching history entr%2?").arg(matches.size()).arg(matches.size()==1?"y":"ies"),QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;DeleteHistoryMatches(history_,W(q));saveHistory();refillHistory();});
    connect(delHost,&QPushButton::clicked,&dialog,[&]{const int i=selectedHistory();if(i<0||i>=(int)history_.size())return;const auto host=HistoryHost(history_[i].url);if(host.empty())return;const auto count=std::count_if(history_.begin(),history_.end(),[&](const HistoryRecord&h){return HistoryHost(h.url)==host;});if(QMessageBox::question(&dialog,"Delete site history",QString("Delete %1 visit%2 for %3?").arg(count).arg(count==1?"":"s").arg(QString::fromStdWString(host)),QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;DeleteHistoryHost(history_,host);saveHistory();refillHistory();});
    connect(clearRange,&QPushButton::clicked,&dialog,[&]{const int choice=range->currentIndex();const quint64 now=NowMs(),hour=60ull*60ull*1000ull,day=24ull*hour;quint64 start=0;QString label=range->currentText();if(choice==0)start=now-hour;else if(choice==1)start=now-day;else if(choice==2)start=now-7*day;else if(choice==3)start=now-28*day;if(QMessageBox::question(&dialog,"Clear history range","Delete browsing history from "+label+"?\n\nRecently Closed is managed separately on its own tab.",QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;if(choice==4)history_.clear();else DeleteHistoryRange(history_,start,now);saveHistory();refillHistory();});
    connect(reopen,&QPushButton::clicked,&dialog,[&]{const int i=selectedRecent();if(i<0||i>=(int)recentlyClosed_.size())return;auto entry=recentlyClosed_[i];recentlyClosed_.erase(recentlyClosed_.begin()+i);saveRecent();const auto url=Q(entry.url);dialog.accept();auto*v=createTab(url,true);v->setProperty("workspace",Q(entry.workspace));v->setProperty("group",Q(entry.group));v->setProperty("pinned",entry.pinned);v->setProperty("keepAwake",entry.keep_awake);applyWorkspaceVisibility();saveState();});connect(recentList,&QListWidget::itemActivated,&dialog,[&](QListWidgetItem*){reopen->click();});
    connect(removeRecent,&QPushButton::clicked,&dialog,[&]{const int i=selectedRecent();if(i<0||i>=(int)recentlyClosed_.size())return;recentlyClosed_.erase(recentlyClosed_.begin()+i);saveRecent();refillRecent();});connect(clearRecent,&QPushButton::clicked,&dialog,[&]{if(recentlyClosed_.empty())return;if(QMessageBox::question(&dialog,"Clear Recently Closed","Remove all recoverable closed-tab entries for this profile?",QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;recentlyClosed_.clear();saveRecent();refillRecent();});
    refillHistory();refillRecent();search->setFocus();dialog.exec();
}

void BrowserWindow::showBookmarks(){showBookmarkManager();}void BrowserWindow::showHistory(){showHistoryManager();}void BrowserWindow::showDownloads(){navigateInternal("webcom:downloads");}void BrowserWindow::showSessions(){navigateInternal("webcom:sessions");}void BrowserWindow::showExtensions(){navigateInternal("webcom:extensions");}void BrowserWindow::showPrivacy(){navigateInternal("webcom:privacy");}void BrowserWindow::showSettings(){navigateInternal("webcom:settings");}void BrowserWindow::showProfiles(){navigateInternal("webcom:profiles");}void BrowserWindow::showWelcome(){navigateInternal("webcom:welcome");}void BrowserWindow::showRecovery(){navigateInternal("webcom:recovery");}void BrowserWindow::showDiagnostics(){navigateInternal("webcom:diagnostics");}void BrowserWindow::showAbout(){navigateInternal("webcom:about");}

void BrowserWindow::saveSession(){if(privateMode_)return;bool ok=false;auto name=QInputDialog::getText(this,"Save session","Name",QLineEdit::Normal,"Session",&ok).trimmed();if(!ok||name.isEmpty())return;NamedSession s; s.name=S(name);s.created_ms=NowMs();for(int i=0;i<tabs_->count();++i){auto*v=qobject_cast<QWebEngineView*>(tabs_->widget(i));if(!v)continue;QString u=v->property("internalUrl").toString();if(u.isEmpty())u=v->url().toString();s.tabs.push_back({S(u),S(v->title()),v->property("pinned").toBool(),S(v->property("workspace").toString())});}std::string err;if(UpsertNamedSession(sessions_,std::move(s),&err)&&SaveNamedSessions(root_,profileName_,sessions_,&err))statusBar()->showMessage("Session saved",3000);else QMessageBox::warning(this,"Sessions",Q(err));}
void BrowserWindow::restoreSession(int index){if(index<0||index>=(int)sessions_.size())return;for(const auto&t:sessions_[index].tabs){auto*v=createTab(Q(t.url),false);v->setProperty("workspace",Q(t.workspace));v->setProperty("pinned",t.pinned);}applyWorkspaceVisibility();}

void BrowserWindow::chooseSearchProvider(){QStringList choices;for(const auto&p:BuiltInSearchProviders())choices<<Q(p.name);choices<<"Custom…";bool ok=false;auto chosen=QInputDialog::getItem(this,"Search engine","Provider",choices,0,false,&ok);if(!ok)return;SearchPreferences next=searchPrefs_;std::string err;if(chosen=="Custom…"){auto name=QInputDialog::getText(this,"Custom search","Name",QLineEdit::Normal,"My Search",&ok);if(!ok)return;auto templ=QInputDialog::getText(this,"Custom search","HTTPS template with {searchTerms}",QLineEdit::Normal,"https://search.example/?q={searchTerms}",&ok);if(!ok)return;if(!SetCustomSearchProvider(next,S(name),S(templ),&err)){QMessageBox::warning(this,"Search",Q(err));return;}}else{for(const auto&p:BuiltInSearchProviders())if(Q(p.name)==chosen)SetBuiltInSearchProvider(next,p.kind,&err);}if(privateMode_||SaveSearchPreferences(root_,profileName_,next,&err)){searchPrefs_=next;omnibox_->setPlaceholderText("Search "+Q(SearchProviderDisplayName(searchPrefs_))+" or type a URL");}else QMessageBox::warning(this,"Search",Q(err));}

void BrowserWindow::refreshBlockerExceptions(){if(privateMode_){runtime_->blocker()->setEnabled(false);return;}const auto hosts=LoadAdBlockerSiteExceptions(root_,profileName_);QSet<QString> set;for(const auto&h:hosts)set.insert(Q(h));runtime_->blocker()->setPausedHosts(set);}
void BrowserWindow::toggleAdBlockForSite(){if(privateMode_)return;auto*v=currentView();if(!v)return;const auto host=AdBlockerHostFromUrl(S(v->url().toString()));if(host.empty())return;auto hosts=LoadAdBlockerSiteExceptions(root_,profileName_);auto it=std::find(hosts.begin(),hosts.end(),host);if(it==hosts.end())hosts.push_back(host);else hosts.erase(it);std::string err;if(SaveAdBlockerSiteExceptions(root_,profileName_,hosts,&err)){refreshBlockerExceptions();v->reload();}else QMessageBox::warning(this,"Ad blocker",Q(err));}
void BrowserWindow::loadBundledBlocker(){if(privateMode_)return;const auto local=QCoreApplication::applicationDirPath()+"/../share/webcom/extensions/webcom-ad-blocker";const auto dev=QCoreApplication::applicationDirPath()+"/extensions/webcom-ad-blocker";const auto xdg=QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation)+"/webcom/extensions/webcom-ad-blocker";const auto source=QFileInfo::exists(local+"/manifest.json")?local:(QFileInfo::exists(dev+"/manifest.json")?dev:xdg);if(QFileInfo::exists(source+"/manifest.json"))runtime_->loadBundledExtension(source);}
void BrowserWindow::installExtension(){if(privateMode_){QMessageBox::information(this,"Extensions","Extensions are disabled in private profiles.");return;}const auto path=QFileDialog::getExistingDirectory(this,"Select unpacked Manifest V3 extension");if(path.isEmpty())return;runtime_->profile()->extensionManager()->installExtension(path);statusBar()->showMessage("Extension installation requested. Open Extensions to inspect status.",5000);}

void BrowserWindow::exportProfileBackup(bool includeActivity){if(privateMode_)return;syncStateFromUi();auto*p=currentSavedProfile();if(!p)return;auto path=QFileDialog::getSaveFileName(this,"Export profile backup",Q(profileName_)+".webcom-backup","WebCom backup (*.webcom-backup)");if(path.isEmpty())return;ProfileBackupOptions o;o.include_browsing_activity=includeActivity;std::string err;if(!ExportProfileBackup(root_,*p,S(path),o,nullptr,&err))QMessageBox::warning(this,"Backup",Q(err));else statusBar()->showMessage("Profile backup exported",4000);}
void BrowserWindow::restoreProfileBackup(){if(privateMode_)return;auto path=QFileDialog::getOpenFileName(this,"Restore profile backup",{},"WebCom backup (*.webcom-backup)");if(path.isEmpty())return;ProfileBackupPackage pkg;std::string err;if(!ReadProfileBackup(S(path),pkg,nullptr,&err)){QMessageBox::warning(this,"Restore",Q(err));return;}bool ok=false;auto name=QInputDialog::getText(this,"Restore profile","New profile name",QLineEdit::Normal,Q(pkg.source_profile+" Restored"),&ok).trimmed();if(!ok||name.isEmpty())return;const auto key=S(name);for(const auto&p:state_.profiles)if(Q(p.name).compare(name,Qt::CaseInsensitive)==0){QMessageBox::warning(this,"Restore","Profile already exists.");return;}if(!RestoreProfileBackupFiles(root_,key,pkg,&err)){QMessageBox::warning(this,"Restore",Q(err));return;}auto restored=pkg.profile;restored.name=key;state_.profiles.push_back(std::move(restored));state_.active_profile=key;if(!SaveState(root_,state_,&err)){state_.profiles.pop_back();RemoveProfileBackupFiles(root_,key);QMessageBox::warning(this,"Restore",Q(err));return;}switchProfile(key);}

void BrowserWindow::clearHistoryRange(PrivacyCleanupRange range){const auto now=NowMs();const auto start=PrivacyCleanupStartMs(range,now);if(range==PrivacyCleanupRange::AllTime)history_.clear();else DeleteHistoryRange(history_,start,now);saveHistory();std::erase_if(recentlyClosed_,[&](const auto&e){return PrivacyCleanupInRange(e.closed_at_ms,range,now);});if(!privateMode_)SaveRecentlyClosed(root_,profileName_,recentlyClosed_);}
void BrowserWindow::clearEngineData(bool cookies,bool cache){if(cookies)runtime_->profile()->cookieStore()->deleteAllCookies();if(cache)runtime_->profile()->clearHttpCache();runtime_->profile()->clearAllVisitedLinks();}
void BrowserWindow::clearBrowsingData(){QStringList ranges{"Last hour","Last 24 hours","Last 7 days","Last 4 weeks","All time"};bool ok=false;auto r=QInputDialog::getItem(this,"Clear browsing data","Time range",ranges,0,false,&ok);if(!ok)return;PrivacyCleanupRange range=PrivacyCleanupRange::LastHour;if(r==ranges[1])range=PrivacyCleanupRange::Last24Hours;else if(r==ranges[2])range=PrivacyCleanupRange::Last7Days;else if(r==ranges[3])range=PrivacyCleanupRange::Last4Weeks;else if(r==ranges[4])range=PrivacyCleanupRange::AllTime;auto answer=QMessageBox::question(this,"Clear browsing data","Clear WebCom History + Recently Closed for this range, and clear cookies/cache for the current Chromium profile?\n\nDownloaded files, bookmarks, workspaces and profile backups are kept.",QMessageBox::Yes|QMessageBox::No,QMessageBox::No);if(answer!=QMessageBox::Yes)return;clearEngineData(true,true);clearHistoryRange(range);showPrivacy();}

void BrowserWindow::captureViewport(){
    auto* view = currentView();
    if (!view) return;
    QString path = QFileDialog::getSaveFileName(this, "Capture viewport", "webcom-capture.png", "PNG image (*.png)");
    if (path.isEmpty()) return;
    if (!path.endsWith(".png", Qt::CaseInsensitive)) path += ".png";
    QByteArray png;
    QBuffer buffer(&png);
    if (!buffer.open(QIODevice::WriteOnly) || !view->grab().save(&buffer, "PNG")) {
        QMessageBox::warning(this, "Capture viewport", "The screenshot could not be captured. The previous file was not changed.");
        return;
    }
    QString error;
    if (!webcom::linuxhost::SaveUserExportAtomically(path, png, &error)) {
        QMessageBox::warning(this, "Capture viewport", "The screenshot could not be saved: " + error);
        return;
    }
    statusBar()->showMessage("Screenshot saved", 3000);
}
void BrowserWindow::readerMode(){
    auto* view=currentView();
    if(!view || !view->page())return;
    // WebEngine JavaScript callbacks can arrive after tab close, navigation or
    // a profile swap. QPointer prevents a use-after-free or stale-page rewrite.
    const QPointer<BrowserWindow> safeWindow(this);
    const QPointer<QWebEngineView> safeView(view);
    const QPointer<QWebEnginePage> sourcePage(view->page());
    const QUrl sourceUrl(view->url());
    view->page()->runJavaScript(
        "({title:document.title,text:(document.querySelector('article')||document.body)?.innerText||''})",
        [safeWindow,safeView,sourcePage,sourceUrl](const QVariant& value){
            if(!safeWindow||!safeView||!sourcePage||safeView->page()!=sourcePage||safeView->url()!=sourceUrl)return;
            const auto map=value.toMap();
            const auto title=map.value("title").toString();
            const auto text=map.value("text").toString().left(250000);
            safeView->setProperty("internalUrl",QStringLiteral("webcom:reader"));
            if(auto* page=static_cast<BrowserPage*>(safeView->page()))
                page->loadTrustedInternalHtml(safeWindow->pageShell(title.isEmpty()?"Reader":title,
                    "<div class=card style='white-space:pre-wrap;line-height:1.75'>"+safeWindow->esc(text)+"</div>"));
            if(safeWindow->currentView()==safeView.data())safeWindow->omnibox_->setText("webcom:reader");
        });
}
void BrowserWindow::onDownload(QWebEngineDownloadRequest* item){
    if(!item)return;
    // Qt may auto-start a complete-page save before the callback. It must not
    // bypass the same deliberate choice required for ordinary downloads.
    if(item->state()!=QWebEngineDownloadRequest::DownloadRequested){
        item->cancel();
        statusBar()->showMessage("Automatic page saves are blocked. Use Save page as PDF.",6000);
        return;
    }
    // A webpage cannot silently populate Downloads or flood WebCom with
    // unbounded save dialogs. Require a deliberate destination choice.
    if(!webcom::linuxhost::MayPromptForDownload(downloadPrompts_,NowMs())){
        item->cancel();
        statusBar()->showMessage("Multiple downloads blocked. Try again in one minute.",6000);
        return;
    }
    const QString suggested=QFileInfo(item->downloadFileName()).fileName();
    if(!webcom::linuxhost::IsSafeSuggestedDownloadName(S(suggested))){
        item->cancel();
        statusBar()->showMessage("Unsafe suggested download filename rejected.",6000);
        return;
    }
    QString folder=QStandardPaths::writableLocation(QStandardPaths::DownloadLocation);
    if(folder.isEmpty())folder=QDir::homePath();
    const QString origin=item->url().toDisplayString(QUrl::RemovePassword);
    const QString selected=QFileDialog::getSaveFileName(this,
        "Save download from " + origin.left(140),QDir(folder).filePath(suggested),"All files (*)");
    if(selected.isEmpty()){item->cancel();return;}
    const QFileInfo target(selected);
    if(!target.isAbsolute() || target.exists() || target.isSymLink() ||
       !target.dir().exists() || !target.dir().isReadable() ||
       !webcom::linuxhost::IsSafeSuggestedDownloadName(S(target.fileName()))){
        item->cancel();
        QMessageBox::warning(this,"Download not saved",
            "Select a new filename in an existing folder. WebCom will not overwrite existing files or follow a destination symlink.");
        return;
    }
    item->setDownloadDirectory(target.absolutePath());
    item->setDownloadFileName(target.fileName());
    DownloadItem row{origin,target.absoluteFilePath(),"Downloading",NowMs()};
    downloads_.push_back(std::move(row));
    const int idx=downloads_.size()-1;
    connect(item,&QWebEngineDownloadRequest::stateChanged,this,[this,idx](QWebEngineDownloadRequest::DownloadState s){
        if(idx<0||idx>=downloads_.size())return;
        if(s==QWebEngineDownloadRequest::DownloadCompleted)downloads_[idx].state="Completed";
        else if(s==QWebEngineDownloadRequest::DownloadInterrupted)downloads_[idx].state="Interrupted";
        else if(s==QWebEngineDownloadRequest::DownloadCancelled)downloads_[idx].state="Cancelled";
        else downloads_[idx].state="Downloading";
        if(currentView()&&currentView()->property("internalUrl").toString()=="webcom:downloads")showDownloads();
    });
    item->accept();
}

bool BrowserWindow::updateEndpointConfigured() const{
    if(!webcom::linux_update_security::IsValidPublicKey(WEBCOM_LINUX_UPDATE_PUBKEY_HEX))return false;
    QString manifest=qEnvironmentVariable("WEBCOM_LINUX_STABLE_MANIFEST_URL");
#ifdef WEBCOM_LINUX_STABLE_MANIFEST_URL
    if(manifest.isEmpty())manifest=QString::fromUtf8(WEBCOM_LINUX_STABLE_MANIFEST_URL);
#endif
    const QUrl url(manifest.trimmed());
    return url.isValid()&&url.scheme()==QStringLiteral("https") && !url.host().isEmpty();
}
bool BrowserWindow::isDefaultBrowser() const{return webcom::linuxhost::QueryDefaultBrowser().is_default;}
void BrowserWindow::makeDefaultBrowser(){if(privateMode_){QMessageBox::information(this,"Default browser","Default-browser setup is available from a normal WebCom window.");return;}const auto before=webcom::linuxhost::QueryDefaultBrowser();if(before.is_default){QMessageBox::information(this,"Default browser","WebCom is already the default web browser for this desktop.");return;}const auto answer=QMessageBox::question(this,"Make WebCom default browser","Ask this desktop to use webcom.desktop as the default web browser for HTTP/HTTPS links?\n\nThis changes only your desktop association and can be reversed from your desktop's Default Applications settings.",QMessageBox::Yes|QMessageBox::No,QMessageBox::No);if(answer!=QMessageBox::Yes)return;QString error;if(!webcom::linuxhost::RequestDefaultBrowser(&error)){QMessageBox::warning(this,"Default browser",error);return;}AppendRuntimeLog(root_,RuntimeLogLevel::Info,"desktop.default_browser","user confirmed xdg-settings default-web-browser",nullptr);QMessageBox::information(this,"Default browser","WebCom is now reported as the default web browser for this desktop.");if(currentView()&&currentView()->property("internalUrl").toString()=="webcom:welcome")showWelcome();}
void BrowserWindow::exportRecoveryReport(){if(privateMode_){QMessageBox::information(this,"Recovery report","Recovery reports are available from a normal profile window.");return;}auto path=QFileDialog::getSaveFileName(this,"Export recovery report","WebCom-Linux-recovery-report.txt","Text report (*.txt)");if(path.isEmpty())return;ReliabilityReportSnapshot snapshot;snapshot.version=QCoreApplication::applicationVersion().toStdString();snapshot.previous_session_unclean=previousRuntimeUnclean_;std::string report=BuildReliabilityReportText(snapshot);report+="\r\n"+ReliabilityReportPrivacyText()+"\r\n";const auto logs=ReadRuntimeLogBundleText(root_);if(!logs.empty())report+="\r\n--- bounded runtime log ---\r\n"+logs;QSaveFile file(path);const auto payload=QByteArray::fromStdString(report);if(!file.open(QIODevice::WriteOnly)||file.write(payload)!=payload.size()||!file.commit()){QMessageBox::warning(this,"Recovery report","The recovery report could not be written.");return;}AppendRuntimeLog(root_,RuntimeLogLevel::Info,"support.recovery_report_exported","explicit local Linux export",nullptr);statusBar()->showMessage("Recovery report saved",4000);}

void BrowserWindow::checkForUpdates(){
    if(!webcom::linux_update_security::IsValidPublicKey(WEBCOM_LINUX_UPDATE_PUBKEY_HEX)){
        QMessageBox::warning(this,"Updates","Signed Linux updates are unavailable in this build because no trusted publisher Ed25519 public key was embedded. Never use an unsigned Stable manifest.");return;
    }
    QString manifest=qEnvironmentVariable("WEBCOM_LINUX_STABLE_MANIFEST_URL");
#ifdef WEBCOM_LINUX_STABLE_MANIFEST_URL
    if(manifest.isEmpty())manifest=QString::fromUtf8(WEBCOM_LINUX_STABLE_MANIFEST_URL);
#endif
    const QUrl manifestUrl(manifest.trimmed());
    if(!manifestUrl.isValid()||manifestUrl.scheme()!=QStringLiteral("https")||manifestUrl.host().isEmpty()){
        QMessageBox::information(this,"Updates","No valid Linux Stable manifest HTTPS URL is configured.");return;
    }
    auto* network=new QNetworkAccessManager(this);
    QNetworkRequest request(manifestUrl);
    request.setAttribute(QNetworkRequest::RedirectPolicyAttribute,QNetworkRequest::NoLessSafeRedirectPolicy);
    request.setTransferTimeout(20000);
    auto* reply=network->get(request);
    reply->setReadBufferSize(16*1024);
    auto manifestBody=std::make_shared<QByteArray>();
    connect(reply,&QIODevice::readyRead,this,[reply,manifestBody]{
        manifestBody->append(reply->read(128*1024+1));
        if(manifestBody->size()>128*1024)reply->abort();
    });
    statusBar()->showMessage("Verifying signed WebCom Linux Stable channel...");
    connect(reply,&QNetworkReply::finished,this,[this,reply,network,manifestUrl,manifestBody]{
        if(reply->error()!=QNetworkReply::NoError||reply->url().scheme()!=QStringLiteral("https")){
            QMessageBox::warning(this,"Updates","Could not securely retrieve the Stable manifest: "+reply->errorString());
            reply->deleteLater();network->deleteLater();return;
        }
        manifestBody->append(reply->read(128*1024+1));
        const QByteArray manifestBytes=*manifestBody;
        reply->deleteLater();
        if(manifestBytes.isEmpty()||manifestBytes.size()>128*1024){
            QMessageBox::warning(this,"Updates","The Stable manifest is empty or exceeds the allowed size.");
            network->deleteLater();return;
        }
        // The signature is hosted alongside the manifest. A pinned key is
        // essential: TLS and a hash inside the same manifest are not signatures.
        QUrl signatureUrl=manifestUrl;
        signatureUrl.setPath(signatureUrl.path()+QStringLiteral(".sig"));
        QNetworkRequest signatureRequest(signatureUrl);
        signatureRequest.setAttribute(QNetworkRequest::RedirectPolicyAttribute,QNetworkRequest::NoLessSafeRedirectPolicy);
        signatureRequest.setTransferTimeout(20000);
        auto* signatureReply=network->get(signatureRequest);
        signatureReply->setReadBufferSize(1024);
        auto signatureBody=std::make_shared<QByteArray>();
        connect(signatureReply,&QIODevice::readyRead,this,[signatureReply,signatureBody]{
            signatureBody->append(signatureReply->read(1024));
            if(signatureBody->size()>1024)signatureReply->abort();
        });
        connect(signatureReply,&QNetworkReply::finished,this,[this,signatureReply,network,manifestBytes,signatureBody]{
            if(signatureReply->error()!=QNetworkReply::NoError||signatureReply->url().scheme()!=QStringLiteral("https")){
                QMessageBox::warning(this,"Updates","The signed Stable manifest could not be verified (signature missing or network error).");
                signatureReply->deleteLater();network->deleteLater();return;
            }
            signatureBody->append(signatureReply->read(1024));
            const QByteArray signatureHex=signatureBody->trimmed();
            signatureReply->deleteLater();network->deleteLater();
            if(!webcom::linux_update_security::VerifyManifestSignature(
                   std::string_view(manifestBytes.constData(),static_cast<std::size_t>(manifestBytes.size())),
                   std::string_view(signatureHex.constData(),static_cast<std::size_t>(signatureHex.size())),
                   WEBCOM_LINUX_UPDATE_PUBKEY_HEX)){
                QMessageBox::warning(this,"Updates","The Stable manifest signature did not match WebCom's pinned publisher key. No update will be downloaded.");return;
            }
            processVerifiedManifest(manifestBytes);
        });
    });
}

void BrowserWindow::processVerifiedManifest(const QByteArray& verifiedBytes){
    // This function must only receive publisher-signed manifest bytes.
    const auto lines=QString::fromUtf8(verifiedBytes).split('\n',Qt::SkipEmptyParts);
    if(lines.isEmpty()||lines[0]!=QStringLiteral("WEBCOM_LINUX_RELEASE\t1")){
        QMessageBox::warning(this,"Updates","Linux Stable manifest has an unsupported format.");return;
    }
    QMap<QString,QString> fields;
    for(int i=1;i<lines.size();++i){
        const auto line=lines[i];const auto tab=line.indexOf('\t');
        if(tab<=0||line.indexOf('\t',tab+1)>=0||fields.contains(line.left(tab))){
            QMessageBox::warning(this,"Updates","Stable manifest has an invalid or duplicate field.");return;
        }
        fields.insert(line.left(tab),line.mid(tab+1));
    }
    for(const auto& key:{QStringLiteral("version"),QStringLiteral("channel"),QStringLiteral("url"),QStringLiteral("sha256"),QStringLiteral("size"),QStringLiteral("published")}){
        if(!fields.contains(key)){QMessageBox::warning(this,"Updates","Linux Stable manifest is missing: "+key);return;}
    }
    if(fields["channel"]!=QStringLiteral("stable")){QMessageBox::warning(this,"Updates","Update manifest is not the Stable channel.");return;}
    const QUrl packageUrl(fields["url"]);
    if(!packageUrl.isValid()||packageUrl.scheme()!=QStringLiteral("https")||packageUrl.host().isEmpty()||
       !packageUrl.path().endsWith(QStringLiteral(".AppImage"))){
        QMessageBox::warning(this,"Updates","Stable update must be an HTTPS AppImage URL.");return;
    }
    const QByteArray sha=fields["sha256"].toLatin1().toLower();
    if(sha.size()!=64||!std::all_of(sha.cbegin(),sha.cend(),[](char c){return(c>='0'&&c<='9')||(c>='a'&&c<='f');})){
        QMessageBox::warning(this,"Updates","Update package SHA-256 is invalid.");return;
    }
    bool sizeOk=false;const qint64 expectedBytes=fields["size"].toLongLong(&sizeOk);
    if(!sizeOk||expectedBytes<=0||expectedBytes>1024ll*1024ll*1024ll){QMessageBox::warning(this,"Updates","Update package size is invalid.");return;}
    const auto remote=QVersionNumber::fromString(fields["version"]);
    const auto local=QVersionNumber::fromString(QCoreApplication::applicationVersion());
    if(remote.isNull()||fields["version"]!=remote.toString()||remote.segmentCount()!=3){
        QMessageBox::warning(this,"Updates","Update version is invalid.");return;
    }
    if(QVersionNumber::compare(remote,local)<=0){QMessageBox::information(this,"Updates","WebCom "+QCoreApplication::applicationVersion()+" is up to date.");return;}
    const auto answer=QMessageBox::question(this,"WebCom verified update",
        "Publisher-signed WebCom "+fields["version"]+" is available.\n\nDownload the verified Linux AppImage? Installation remains manual.",
        QMessageBox::Yes|QMessageBox::No,QMessageBox::Yes);
    if(answer==QMessageBox::Yes)downloadVerifiedUpdate(packageUrl,sha,expectedBytes);
}

void BrowserWindow::downloadVerifiedUpdate(const QUrl& url,const QByteArray& expectedSha256,qint64 expectedBytes){
    if(!url.isValid()||url.scheme()!=QStringLiteral("https")||expectedBytes<=0||expectedBytes>1024ll*1024ll*1024ll)return;
    const QString directory=QStandardPaths::writableLocation(QStandardPaths::DownloadLocation);
    if(directory.isEmpty()||!QDir().mkpath(directory)){
        QMessageBox::warning(this,"Updates","The Downloads folder could not be created.");return;
    }
    // Deterministic trusted name, never a path supplied by an HTTP response.
    const QString base=QStringLiteral("WebCom-v3-update-")+QString::fromLatin1(expectedSha256.left(16));
    QString destination=directory+"/"+base+QStringLiteral(".AppImage");
    for(int i=1;QFileInfo::exists(destination)&&i<=100;++i)
        destination=directory+"/"+base+"-"+QString::number(i)+QStringLiteral(".AppImage");
    if(QFileInfo::exists(destination)){
        QMessageBox::warning(this,"Updates","Too many downloaded copies of this update already exist.");return;
    }
    struct DownloadState {
        explicit DownloadState(const QString& path):file(path){}
        QSaveFile file;
        QCryptographicHash hash{QCryptographicHash::Sha256};
        qint64 received=0;
        QString failure;
    };
    auto state=std::make_shared<DownloadState>(destination);
    if(!state->file.open(QIODevice::WriteOnly)){
        QMessageBox::warning(this,"Updates","Cannot safely create the update file in Downloads.");return;
    }
    auto* network=new QNetworkAccessManager(this);
    QNetworkRequest request(url);
    request.setAttribute(QNetworkRequest::RedirectPolicyAttribute,QNetworkRequest::NoLessSafeRedirectPolicy);
    request.setTransferTimeout(120000);
    auto* reply=network->get(request);
    reply->setReadBufferSize(256*1024); // prevent a huge package from filling browser memory
    statusBar()->showMessage("Downloading and verifying publisher-signed WebCom update...");
    const auto consume=[reply,state,expectedBytes]{
        while(reply->bytesAvailable()>0 && state->failure.isEmpty()){
            const QByteArray chunk=reply->read(qMin<qint64>(reply->bytesAvailable(),256*1024));
            if(chunk.isEmpty())break;
            if(static_cast<qint64>(chunk.size())>expectedBytes-state->received){
                state->failure=QStringLiteral("Update response exceeded signed size bound");
                state->file.cancelWriting();reply->abort();return;
            }
            if(state->file.write(chunk)!=chunk.size()){
                state->failure=QStringLiteral("Could not safely write the downloaded update");
                state->file.cancelWriting();reply->abort();return;
            }
            state->hash.addData(chunk);
            state->received+=chunk.size();
        }
    };
    connect(reply,&QIODevice::readyRead,this,consume);
    connect(reply,&QNetworkReply::finished,this,[this,reply,network,state,consume,expectedSha256,expectedBytes,destination]{
        consume();
        const auto cleanup=[&]{reply->deleteLater();network->deleteLater();};
        if(!state->failure.isEmpty()||reply->error()!=QNetworkReply::NoError||reply->url().scheme()!=QStringLiteral("https")){
            const QString message=state->failure.isEmpty()?reply->errorString():state->failure;
            state->file.cancelWriting();QMessageBox::warning(this,"Updates","Update download failed: "+message);cleanup();return;
        }
        if(state->received!=expectedBytes||state->hash.result().toHex()!=expectedSha256){
            state->file.cancelWriting();QMessageBox::warning(this,"Updates","Downloaded update size or SHA-256 differs from the signed manifest. No file was saved.");cleanup();return;
        }
        if(!state->file.commit()){
            QMessageBox::warning(this,"Updates","The verified update could not be saved to Downloads.");cleanup();return;
        }
        cleanup();
        QMessageBox::information(this,"Update verified","Signed manifest and downloaded AppImage verified:\n"+destination+"\n\nWebCom will not install it automatically. Close the browser before updating.");
    });
}

void BrowserWindow::openPrivateWindow(){auto*w=new BrowserWindow(true);w->setAttribute(Qt::WA_DeleteOnClose);w->show();}
