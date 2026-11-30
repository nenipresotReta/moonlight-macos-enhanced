#import <Foundation/Foundation.h>
#include <stdatomic.h>

static const float POLL_RATE = 2.0f;
static const unsigned pollCount = 10000;
static _Atomic unsigned liveProbes;

@interface Probe : NSObject
@end

@implementation Probe
- (instancetype)init {
    self = [super init];
    if (self) {
        ++liveProbes;
    }
    return self;
}

- (void)dealloc {
    --liveProbes;
    [super dealloc];
}
@end

// Keep the production cancellation loop but skip sleeping between polls.
@interface FakeThread : NSObject
+ (void)sleepForTimeInterval:(NSTimeInterval)time;
@end

@implementation FakeThread
+ (void)sleepForTimeInterval:(NSTimeInterval)time {}
@end

@interface Worker : NSOperation
@property (nonatomic, readonly) unsigned pollsCompleted;
@property (nonatomic, readonly) unsigned peakRetainedFromPriorPolls;
@end

@implementation Worker
- (void)discoverHost {
    _peakRetainedFromPriorPolls = MAX(_peakRetainedFromPriorPolls, liveProbes);
    [[[Probe alloc] init] autorelease];
    if (++_pollsCompleted == pollCount) {
        [self cancel];
    }
}

#define NSThread FakeThread
__MAIN__
#undef NSThread
@end

int main(void) {
    @autoreleasepool {
        NSOperationQueue *queue = [NSOperationQueue new];
        Worker *worker = [Worker new];
        [queue addOperation:worker];
        [worker waitUntilFinished];

        printf("cycles=%u peak-retained-from-prior-polls=%u\n",
               worker.pollsCompleted, worker.peakRetainedFromPriorPolls);
        BOOL passed = worker.pollsCompleted == pollCount &&
                      worker.peakRetainedFromPriorPolls == 0;
        [worker release];
        [queue release];
        return passed ? 0 : 1;
    }
}
