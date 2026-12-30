// Hosted in the bundled Python process. Only the launch URL and a close guard
// cross this boundary. The web page has no native scripting bridge.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#ifdef DJ_SPARKLE
#import <Sparkle/Sparkle.h>
#endif

typedef int (*DJCanClose)(void);

@interface DJWindow : NSObject <NSApplicationDelegate, NSWindowDelegate,
                                  WKNavigationDelegate, WKUIDelegate>
@property(nonatomic, strong) NSWindow *window;
@property(nonatomic, strong) WKWebView *view;
@property(nonatomic, copy) NSURL *startURL;
@property(nonatomic) DJCanClose canClose;
#ifdef DJ_SPARKLE
@property(nonatomic, strong) SPUStandardUpdaterController *updates;
- (void)toggleUpdates:(NSMenuItem *)sender;
#endif
@end

static NSMenu *submenu(NSMenu *bar, NSString *title) {
    NSMenuItem *item = [bar addItemWithTitle:title action:nil keyEquivalent:@""];
    item.submenu = [[NSMenu alloc] initWithTitle:title];
    return item.submenu;
}

static void installMenus(DJWindow *controller) {
    NSMenu *bar = [NSMenu new];
    NSMenu *app = submenu(bar, @"DJ Library Sync");
    [app addItemWithTitle:@"About DJ Library Sync" action:@selector(orderFrontStandardAboutPanel:) keyEquivalent:@""];
#ifdef DJ_SPARKLE
    [app addItemWithTitle:@"Check for Updates…" action:@selector(checkForUpdates:)
            keyEquivalent:@""].target = controller.updates;
    [app addItemWithTitle:@"Update Automatically" action:@selector(toggleUpdates:)
            keyEquivalent:@""].target = controller;
#endif
    [app addItem:[NSMenuItem separatorItem]];
    [app addItemWithTitle:@"Hide DJ Library Sync" action:@selector(hide:) keyEquivalent:@"h"];
    [app addItemWithTitle:@"Quit DJ Library Sync" action:@selector(terminate:) keyEquivalent:@"q"];
    NSMenu *file = submenu(bar, @"File");
    [file addItemWithTitle:@"Close Window" action:@selector(performClose:) keyEquivalent:@"w"];
    NSMenu *edit = submenu(bar, @"Edit");
    [edit addItemWithTitle:@"Undo" action:@selector(undo:) keyEquivalent:@"z"];
    [edit addItemWithTitle:@"Redo" action:@selector(redo:) keyEquivalent:@"Z"];
    [edit addItem:[NSMenuItem separatorItem]];
    [edit addItemWithTitle:@"Cut" action:@selector(cut:) keyEquivalent:@"x"];
    [edit addItemWithTitle:@"Copy" action:@selector(copy:) keyEquivalent:@"c"];
    [edit addItemWithTitle:@"Paste" action:@selector(paste:) keyEquivalent:@"v"];
    [edit addItemWithTitle:@"Select All" action:@selector(selectAll:) keyEquivalent:@"a"];
    NSMenu *window = submenu(bar, @"Window");
    [window addItemWithTitle:@"Minimize" action:@selector(performMiniaturize:) keyEquivalent:@"m"];
    [window addItemWithTitle:@"Zoom" action:@selector(performZoom:) keyEquivalent:@""];
    NSApp.windowsMenu = window;
    NSApp.mainMenu = bar;
}

// Let Python unwind and close its loopback socket, including for Command-Q.
static void stopWindow(void) {
    [NSApp stop:nil];
    [NSApp postEvent:[NSEvent otherEventWithType:NSEventTypeApplicationDefined
        location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:0 context:nil
        subtype:0 data1:0 data2:0] atStart:YES];
}

@implementation DJWindow

- (void)applicationDidFinishLaunching:(NSNotification *)note {
#ifdef DJ_SPARKLE
    // Only the main app starts an update cycle, never a background CLI worker.
    self.updates = [[SPUStandardUpdaterController alloc] initWithUpdaterDelegate:nil
                                                            userDriverDelegate:nil];
#endif
    installMenus(self);
    NSRect screen = NSScreen.mainScreen.visibleFrame;
    NSRect rect = NSMakeRect(0, 0, MIN(1160, screen.size.width - 36),
                                  MIN(820, screen.size.height - 70));
    self.window = [[NSWindow alloc] initWithContentRect:rect
        styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable |
                  NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable
        backing:NSBackingStoreBuffered defer:NO];
    self.window.delegate = self;
    self.window.releasedWhenClosed = NO;
    self.window.title = @"DJ Library Sync";
    self.window.contentMinSize = NSMakeSize(720, 520);
    [self.window center];
    [self.window setFrameAutosaveName:@"DJLibrarySyncWindow"];

    WKWebViewConfiguration *config = [WKWebViewConfiguration new];
    config.websiteDataStore = WKWebsiteDataStore.nonPersistentDataStore;
    self.view = [[WKWebView alloc] initWithFrame:rect configuration:config];
    self.view.navigationDelegate = self;
    self.view.UIDelegate = self;
    self.window.contentView = self.view;
    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
    [self.view loadRequest:[NSURLRequest requestWithURL:self.startURL]];
}

- (void)webView:(WKWebView *)view decidePolicyForNavigationAction:(WKNavigationAction *)action
    decisionHandler:(void (^)(WKNavigationActionPolicy))decide {
    // Only the exact setup page in this window. Authentication is opened by
    // the existing Spotify and TIDAL clients, never by navigating this view.
    NSURL *url = action.request.URL;
    BOOL local = action.targetFrame.isMainFrame &&
        [url.scheme isEqual:self.startURL.scheme] && [url.host isEqual:self.startURL.host] &&
        [url.port isEqual:self.startURL.port] && [url.path isEqual:@"/"] &&
        !url.user && !url.password && !url.query;
    decide(local ? WKNavigationActionPolicyAllow : WKNavigationActionPolicyCancel);
}

- (void)webView:(WKWebView *)view runJavaScriptConfirmPanelWithMessage:(NSString *)message
    initiatedByFrame:(WKFrameInfo *)frame completionHandler:(void (^)(BOOL))answer {
    NSAlert *alert = [NSAlert new];
    alert.messageText = @"DJ Library Sync";
    alert.informativeText = message;
    [alert addButtonWithTitle:@"Continue"];
    [alert addButtonWithTitle:@"Cancel"].keyEquivalent = @"\e";
    [alert beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse result) {
        answer(result == NSAlertFirstButtonReturn);
    }];
}

- (void)showLoadError {
    if (self.window.attachedSheet) return;
    NSAlert *alert = [NSAlert new];
    alert.messageText = @"Couldn’t load DJ Library Sync";
    alert.informativeText = @"Retry to reopen your saved settings.";
    [alert addButtonWithTitle:@"Retry"];
    [alert addButtonWithTitle:@"Quit"];
    [alert beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse result) {
        if (result == NSAlertFirstButtonReturn) {
            [self.view loadRequest:[NSURLRequest requestWithURL:self.startURL]];
        } else {
            [NSApp terminate:nil];
        }
    }];
}

- (void)webView:(WKWebView *)view didFailProvisionalNavigation:(WKNavigation *)nav
    withError:(NSError *)error {
    if (error.code != NSURLErrorCancelled) [self showLoadError];
}

- (void)webViewWebContentProcessDidTerminate:(WKWebView *)view {
    [self showLoadError];
}

#ifdef DJ_SPARKLE
- (BOOL)validateMenuItem:(NSMenuItem *)item {
    if (item.action == @selector(toggleUpdates:)) {
        SPUUpdater *updater = self.updates.updater;
        item.state = (updater.automaticallyChecksForUpdates && updater.automaticallyDownloadsUpdates)
            ? NSControlStateValueOn : NSControlStateValueOff;
    }
    return YES;
}

- (void)toggleUpdates:(NSMenuItem *)sender {
    BOOL enabled = sender.state != NSControlStateValueOn;
    SPUUpdater *updater = self.updates.updater;
    updater.automaticallyChecksForUpdates = enabled;
    updater.automaticallyDownloadsUpdates = enabled;
}
#endif

- (BOOL)windowShouldClose:(NSWindow *)window {
    if (window.attachedSheet) return NO;
    if (self.canClose()) {
        stopWindow();
    } else {
        NSAlert *alert = [NSAlert new];
        alert.messageText = @"An action is still running";
        alert.informativeText = @"Wait for it to finish before closing DJ Library Sync.";
        [alert beginSheetModalForWindow:window completionHandler:nil];
    }
    return NO;
}

- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)sender {
    [self windowShouldClose:self.window];
    return NSTerminateCancel;
}

@end

void DJRunWindow(const char *url, DJCanClose canClose) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        DJWindow *controller = [DJWindow new];
        controller.startURL = [NSURL URLWithString:[NSString stringWithUTF8String:url]];
        controller.canClose = canClose;
        NSApp.delegate = controller;
        [NSApp run];
        [controller.window orderOut:nil];
        NSApp.delegate = nil;
    }
}

// Called from the server thread when the UI's own Quit action completes.
void DJStopWindow(void) {
    dispatch_async(dispatch_get_main_queue(), ^{ stopWindow(); });
}
