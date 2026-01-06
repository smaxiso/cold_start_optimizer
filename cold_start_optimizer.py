#!/usr/bin/env python3
"""
Vercel Cold Start Optimizer
Finds the optimal interval to keep a serverless function warm.
"""

import time
import requests
import sys
import urllib3
import argparse
from datetime import datetime

# Default Configuration
DEFAULT_ENDPOINT = "https://smaxiso-github-io.vercel.app/health"
DEFAULT_COLD_START_THRESHOLD = 1.0  # seconds - if response > this, it's a cold start
DEFAULT_MIN_INTERVAL_MINUTES = 1
DEFAULT_MAX_INTERVAL_MINUTES = 15
DEFAULT_INITIAL_INTERVAL_MINUTES = 9
DEFAULT_VERIFY_SSL = True  # Set to False if SSL certificate verification fails

# Global configuration (will be set from args or defaults)
ENDPOINT = DEFAULT_ENDPOINT
COLD_START_THRESHOLD = DEFAULT_COLD_START_THRESHOLD
MIN_INTERVAL_MINUTES = DEFAULT_MIN_INTERVAL_MINUTES
MAX_INTERVAL_MINUTES = DEFAULT_MAX_INTERVAL_MINUTES
INITIAL_INTERVAL_MINUTES = DEFAULT_INITIAL_INTERVAL_MINUTES
VERIFY_SSL = DEFAULT_VERIFY_SSL

# Colors for output
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    END = '\033[0m'
    BOLD = '\033[1m'

def print_header():
    """Print script header"""
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*60}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.CYAN}Vercel Cold Start Optimizer{Colors.END}")
    print(f"{Colors.CYAN}{'='*60}{Colors.END}\n")
    print(f"Endpoint: {Colors.BLUE}{ENDPOINT}{Colors.END}")
    print(f"Cold start threshold: {Colors.YELLOW}{COLD_START_THRESHOLD}s{Colors.END}")
    print(f"Testing range: {MIN_INTERVAL_MINUTES}-{MAX_INTERVAL_MINUTES} minutes\n")

def make_request():
    """Make HTTP request and measure response time"""
    try:
        start_time = time.time()
        response = requests.get(ENDPOINT, timeout=30, verify=VERIFY_SSL)
        elapsed = time.time() - start_time
        
        return {
            'success': True,
            'elapsed': elapsed,
            'status_code': response.status_code,
            'is_cold_start': elapsed > COLD_START_THRESHOLD
        }
    except requests.exceptions.SSLError as e:
        # If SSL verification fails, try without verification
        if VERIFY_SSL:
            try:
                start_time = time.time()
                response = requests.get(ENDPOINT, timeout=30, verify=False)
                elapsed = time.time() - start_time
                print(f"{Colors.YELLOW}⚠️  SSL verification failed, continuing without verification{Colors.END}")
                return {
                    'success': True,
                    'elapsed': elapsed,
                    'status_code': response.status_code,
                    'is_cold_start': elapsed > COLD_START_THRESHOLD
                }
            except Exception as e2:
                return {
                    'success': False,
                    'error': str(e2),
                    'elapsed': 0,
                    'is_cold_start': True
                }
        else:
            return {
                'success': False,
                'error': str(e),
                'elapsed': 0,
                'is_cold_start': True
            }
    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'elapsed': 0,
            'is_cold_start': True
        }

def format_time(seconds):
    """Format time in human-readable format"""
    if seconds < 1:
        return f"{seconds*1000:.0f}ms"
    return f"{seconds:.2f}s"

def wait_with_countdown(minutes):
    """Wait for specified minutes with countdown"""
    total_seconds = minutes * 60
    print(f"\n{Colors.YELLOW}⏳ Waiting {minutes} minute(s)...{Colors.END}")
    
    for remaining in range(total_seconds, 0, -1):
        mins, secs = divmod(remaining, 60)
        time_str = f"{mins:02d}:{secs:02d}"
        print(f"\r{Colors.YELLOW}   Time remaining: {time_str}{Colors.END}", end='', flush=True)
        time.sleep(1)
    
    print(f"\r{' '*50}\r", end='')  # Clear the line

def test_interval(interval_minutes, test_number, total_tests):
    """Test a specific interval"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    
    print(f"\n{Colors.BOLD}[Test {test_number}/{total_tests}] Interval: {interval_minutes} minutes{Colors.END}")
    print(f"{Colors.CYAN}Time: {timestamp}{Colors.END}")
    
    # Wait for the interval
    wait_with_countdown(interval_minutes)
    
    # Make request
    print(f"{Colors.BLUE}🌐 Making request...{Colors.END}")
    result = make_request()
    
    if not result['success']:
        print(f"{Colors.RED}❌ Request failed: {result['error']}{Colors.END}")
        return None
    
    # Display results
    elapsed = result['elapsed']
    status = result['status_code']
    
    if result['is_cold_start']:
        print(f"{Colors.RED}❄️  COLD START detected!{Colors.END}")
        print(f"   Response time: {Colors.RED}{format_time(elapsed)}{Colors.END} (Status: {status})")
    else:
        print(f"{Colors.GREEN}🔥 Function is WARM!{Colors.END}")
        print(f"   Response time: {Colors.GREEN}{format_time(elapsed)}{Colors.END} (Status: {status})")
    
    return result

def find_optimal_interval():
    """Find the optimal keep-alive interval using binary search"""
    print_header()
    
    # Initial warm-up request
    print(f"{Colors.BOLD}Step 1: Initial warm-up request{Colors.END}")
    print(f"{Colors.BLUE}🌐 Making initial request to warm up the function...{Colors.END}")
    initial = make_request()
    
    if not initial['success']:
        print(f"{Colors.RED}❌ Initial request failed. Exiting.{Colors.END}")
        sys.exit(1)
    
    print(f"{Colors.GREEN}✓ Initial request successful: {format_time(initial['elapsed'])}{Colors.END}")
    
    # Binary search for optimal interval
    print(f"\n{Colors.BOLD}Step 2: Finding optimal interval{Colors.END}")
    
    min_interval = MIN_INTERVAL_MINUTES
    max_interval = MAX_INTERVAL_MINUTES
    optimal_interval = None
    test_number = 0
    first_test = True  # Flag to use initial interval for first test
    
    # Calculate total possible tests
    import math
    total_tests = math.ceil(math.log2(MAX_INTERVAL_MINUTES - MIN_INTERVAL_MINUTES + 1)) + 1
    
    while min_interval <= max_interval:
        test_number += 1
        if first_test:
            # Start with the initial interval (9 minutes)
            current_interval = INITIAL_INTERVAL_MINUTES
            first_test = False
        else:
            current_interval = (min_interval + max_interval) // 2
        
        result = test_interval(current_interval, test_number, total_tests)
        
        if result is None:
            print(f"\n{Colors.RED}Test failed. Retrying with shorter interval...{Colors.END}")
            max_interval = current_interval - 1
            continue
        
        if result['is_cold_start']:
            # Cold start detected - need shorter interval
            print(f"{Colors.YELLOW}→ Interval too long, trying shorter...{Colors.END}")
            max_interval = current_interval - 1
        else:
            # Function stayed warm - try longer interval
            print(f"{Colors.GREEN}→ Function stayed warm, trying longer interval...{Colors.END}")
            optimal_interval = current_interval
            min_interval = current_interval + 1
    
    # Final results
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*60}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.GREEN}✓ Optimization Complete!{Colors.END}")
    print(f"{Colors.CYAN}{'='*60}{Colors.END}\n")
    
    if optimal_interval:
        print(f"{Colors.BOLD}Optimal keep-alive interval: {Colors.GREEN}{optimal_interval} minutes{Colors.END}\n")
        print(f"{Colors.YELLOW}Recommended cron schedule:{Colors.END}")
        print(f"  {Colors.CYAN}*/{optimal_interval} * * * *{Colors.END}\n")
        
        # Additional recommendations
        buffer_interval = max(1, optimal_interval - 1)
        print(f"{Colors.YELLOW}With safety buffer (recommended):{Colors.END}")
        print(f"  {Colors.CYAN}*/{buffer_interval} * * * *{Colors.END}")
        print(f"  {Colors.BLUE}(Runs every {buffer_interval} minutes to ensure function never goes cold){Colors.END}\n")
        
        # Cost estimate
        daily_invocations_optimal = (24 * 60) // optimal_interval
        daily_invocations_buffer = (24 * 60) // buffer_interval
        print(f"{Colors.YELLOW}Invocations per day:{Colors.END}")
        print(f"  Optimal: {Colors.CYAN}{daily_invocations_optimal} invocations/day{Colors.END}")
        print(f"  With buffer: {Colors.CYAN}{daily_invocations_buffer} invocations/day{Colors.END}")
    else:
        print(f"{Colors.RED}❌ Could not find optimal interval.{Colors.END}")
        print(f"{Colors.YELLOW}Recommendation: Use */3 * * * * (every 3 minutes){Colors.END}")
    
    print()

def linear_search_mode():
    """Alternative: Linear search from long to short intervals"""
    print_header()
    print(f"{Colors.BOLD}Running linear search mode...{Colors.END}\n")
    
    # Initial warm-up
    print(f"{Colors.BLUE}🌐 Initial warm-up...{Colors.END}")
    make_request()
    print(f"{Colors.GREEN}✓ Warmed up{Colors.END}")
    
    # Test from longest to shortest
    for interval in range(INITIAL_INTERVAL_MINUTES, MIN_INTERVAL_MINUTES - 1, -1):
        result = test_interval(interval, INITIAL_INTERVAL_MINUTES - interval + 1, 
                              INITIAL_INTERVAL_MINUTES - MIN_INTERVAL_MINUTES + 1)
        
        if result and result['is_cold_start']:
            optimal = interval + 1
            print(f"\n{Colors.BOLD}{Colors.GREEN}✓ Found optimal interval: {optimal} minutes{Colors.END}")
            print(f"{Colors.YELLOW}Cron schedule: */{optimal} * * * *{Colors.END}\n")
            return
    
    print(f"\n{Colors.GREEN}✓ Function stays warm even at {MIN_INTERVAL_MINUTES} minute interval!{Colors.END}\n")

def parse_arguments():
    """Parse command-line arguments"""
    parser = argparse.ArgumentParser(
        description='Vercel Cold Start Optimizer - Finds the optimal interval to keep a serverless function warm.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Binary search (default)
  python cold_start_optimizer.py
  
  # Binary search with custom endpoint
  python cold_start_optimizer.py --mode 1 --endpoint https://example.com/health
  
  # Quick test with 5 minute interval
  python cold_start_optimizer.py --mode 3 --interval 5
  
  # Linear search with custom thresholds
  python cold_start_optimizer.py --mode 2 --min-interval 2 --max-interval 10
        """
    )
    
    parser.add_argument(
        '--mode', '-m',
        type=int,
        choices=[1, 2, 3],
        help='Mode: 1=Binary search (faster), 2=Linear search, 3=Quick test'
    )
    
    parser.add_argument(
        '--endpoint', '-e',
        type=str,
        default=None,
        help=f'Endpoint URL (default: {DEFAULT_ENDPOINT})'
    )
    
    parser.add_argument(
        '--threshold', '-t',
        type=float,
        default=None,
        help=f'Cold start threshold in seconds (default: {DEFAULT_COLD_START_THRESHOLD})'
    )
    
    parser.add_argument(
        '--min-interval',
        type=int,
        default=None,
        help=f'Minimum interval in minutes (default: {DEFAULT_MIN_INTERVAL_MINUTES})'
    )
    
    parser.add_argument(
        '--max-interval',
        type=int,
        default=None,
        help=f'Maximum interval in minutes (default: {DEFAULT_MAX_INTERVAL_MINUTES})'
    )
    
    parser.add_argument(
        '--initial-interval',
        type=int,
        default=None,
        help=f'Initial interval in minutes for first test (default: {DEFAULT_INITIAL_INTERVAL_MINUTES})'
    )
    
    parser.add_argument(
        '--interval',
        type=int,
        default=None,
        help='Interval in minutes for quick test mode (mode 3)'
    )
    
    parser.add_argument(
        '--no-ssl-verify',
        action='store_true',
        help='Disable SSL certificate verification'
    )
    
    return parser.parse_args()

if __name__ == "__main__":
    args = parse_arguments()
    
    # Set configuration from arguments
    if args.endpoint:
        ENDPOINT = args.endpoint
    if args.threshold is not None:
        COLD_START_THRESHOLD = args.threshold
    if args.min_interval is not None:
        MIN_INTERVAL_MINUTES = args.min_interval
    if args.max_interval is not None:
        MAX_INTERVAL_MINUTES = args.max_interval
    if args.initial_interval is not None:
        INITIAL_INTERVAL_MINUTES = args.initial_interval
    if args.no_ssl_verify:
        VERIFY_SSL = False
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    # Validate intervals
    if MIN_INTERVAL_MINUTES >= MAX_INTERVAL_MINUTES:
        print(f"{Colors.RED}❌ Error: min-interval must be less than max-interval{Colors.END}")
        sys.exit(1)
    
    if INITIAL_INTERVAL_MINUTES < MIN_INTERVAL_MINUTES or INITIAL_INTERVAL_MINUTES > MAX_INTERVAL_MINUTES:
        print(f"{Colors.YELLOW}⚠️  Warning: initial-interval adjusted to fit within min-max range{Colors.END}")
        INITIAL_INTERVAL_MINUTES = max(MIN_INTERVAL_MINUTES, min(INITIAL_INTERVAL_MINUTES, MAX_INTERVAL_MINUTES))
    
    try:
        # Get mode from args or prompt user
        if args.mode is not None:
            choice = str(args.mode)
        else:
            print(f"\n{Colors.BOLD}Select mode:{Colors.END}")
            print(f"1. Binary search (faster, recommended)")
            print(f"2. Linear search (slower but thorough)")
            print(f"3. Quick test (single interval test)\n")
            choice = input(f"{Colors.CYAN}Enter choice (1-3, default=1): {Colors.END}").strip() or "1"
        
        if choice == "1":
            find_optimal_interval()
        elif choice == "2":
            linear_search_mode()
        elif choice == "3":
            if args.interval is not None:
                interval = args.interval
            else:
                interval = int(input(f"{Colors.CYAN}Enter interval in minutes (default=5): {Colors.END}") or "5")
            print_header()
            make_request()  # Warm up
            test_interval(interval, 1, 1)
        else:
            print(f"{Colors.RED}Invalid choice{Colors.END}")
            
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}⚠️  Interrupted by user{Colors.END}\n")
        sys.exit(0)
    except Exception as e:
        print(f"\n{Colors.RED}❌ Error: {e}{Colors.END}\n")
        sys.exit(1)
