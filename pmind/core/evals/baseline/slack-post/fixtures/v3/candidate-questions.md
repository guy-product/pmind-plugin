# Candidate questions for the telematics research (my rough list)

1. Does the FleetPulse feed give live location per van, and how often (every few seconds, every minute)?
   Docs: FleetPulse API overview page says "near real time"
   Ravi, 03-02: thinks it is every 30 seconds
   Answer yes, partly or no; say where you saw it
2. Does the feed send an engine-off event, and does it carry the time the engine stopped? For Brightfield, a stopped van at a job site is normal
3. Which API endpoint returns the location stream, and is it REST or webhooks?
4. Which OAuth scopes does our app need to read location?
5. Which FleetPulse plan tier includes API access, and is Brightfield on it?
6. Can a driver fake a GPS location to look like they are on site?
7. How late can events arrive, and are they in order? Brightfield dispatchers act within minutes
8. Can we get a FleetPulse test org with a few fake vans?
9. Can the feed tell a live van from a FleetPulse sandbox or demo van, so test data never reaches a customer's map?
10. What does the feed send when a van is out of coverage: nothing, the last known point, or a flag?
