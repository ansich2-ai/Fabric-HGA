package main

import (
	"encoding/json"
	"fmt"
	"log"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

// CollateRequestsContract implements the chaincode for collating requests
type CollateRequestsContract struct {
	contractapi.Contract
}

// TransportRequest represents a transportation request from any organization
type TransportRequest struct {
	ID                 string `json:"id"`
	ItemToSend         string `json:"itemToSend"`
	Source             string `json:"source"`
	Destination        string `json:"destination"`
	Priority           string `json:"priority"`
	LastDateOfDespatch string `json:"lastDateOfDespatch"`
	Status             string `json:"status"`
	VehiclesRequired   string `json:"vehiclesRequired"`
	SubmittedBy        string `json:"submittedBy"` // Original submitter (Org1/Org2/Org3)
	CollatedBy         string `json:"collatedBy"`  // Organization that collated it (Org4)
	CollatedAt         string `json:"collatedAt"`  // Timestamp when collated
}

// CollatedSummary represents a summary of collated requests
type CollatedSummary struct {
	ID                string         `json:"id"`
	TotalRequests     int            `json:"totalRequests"`
	PendingCount      int            `json:"pendingCount"`
	InTransitCount    int            `json:"inTransitCount"`
	RequestIDs        []string       `json:"requestIds"`
	CollatedBy        string         `json:"collatedBy"`
	CollatedAt        string         `json:"collatedAt"`
	PriorityBreakdown map[string]int `json:"priorityBreakdown"`
}

// CollateRequests allows Org4 to collate all PENDING and IN_TRANSIT requests
func (c *CollateRequestsContract) CollateRequests(ctx contractapi.TransactionContextInterface, summaryID string, requests []byte) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org4MSP to collate requests
	if mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to collate requests. Only Org4MSP can perform collation operations", mspID)
	}

	// Parse the requests array
	var requestList []*TransportRequest
	err = json.Unmarshal(requests, &requestList)
	if err != nil {
		return fmt.Errorf("failed to parse requests: %s", err.Error())
	}

	// Validate and store each request
	pendingCount := 0
	inTransitCount := 0
	requestIDs := []string{}
	priorityBreakdown := make(map[string]int)

	for _, req := range requestList {
		// Validate status is PENDING or IN_TRANSIT
		if req.Status != "PENDING" && req.Status != "IN_TRANSIT" {
			return fmt.Errorf("request %s has invalid status %s. Only PENDING and IN_TRANSIT requests can be collated", req.ID, req.Status)
		}

		// Set collation metadata
		req.CollatedBy = mspID
		req.CollatedAt = time.Now().Format(time.RFC3339)

		// Store the request
		reqJSON, err := json.Marshal(req)
		if err != nil {
			return err
		}

		err = ctx.GetStub().PutState(req.ID, reqJSON)
		if err != nil {
			return fmt.Errorf("failed to store request %s: %s", req.ID, err.Error())
		}

		// Update counters
		requestIDs = append(requestIDs, req.ID)
		if req.Status == "PENDING" {
			pendingCount++
		} else if req.Status == "IN_TRANSIT" {
			inTransitCount++
		}

		// Track priority breakdown
		priorityBreakdown[req.Priority]++
	}

	// Create summary
	summary := CollatedSummary{
		ID:                summaryID,
		TotalRequests:     len(requestList),
		PendingCount:      pendingCount,
		InTransitCount:    inTransitCount,
		RequestIDs:        requestIDs,
		CollatedBy:        mspID,
		CollatedAt:        time.Now().Format(time.RFC3339),
		PriorityBreakdown: priorityBreakdown,
	}

	summaryJSON, err := json.Marshal(summary)
	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(summaryID, summaryJSON)
}

// AddSingleRequest allows Org4 to add a single PENDING or IN_TRANSIT request to collation
func (c *CollateRequestsContract) AddSingleRequest(ctx contractapi.TransactionContextInterface, id string, itemToSend string, source string, destination string, priority string, lastDateOfDespatch string, status string, vehiclesRequired string, submittedBy string) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org4MSP to collate requests
	if mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to collate requests. Only Org4MSP can perform collation operations", mspID)
	}

	// Validate status
	if status != "PENDING" && status != "IN_TRANSIT" {
		return fmt.Errorf("invalid status %s. Only PENDING and IN_TRANSIT requests can be collated", status)
	}

	// Check if request already exists
	existingReq, err := ctx.GetStub().GetState(id)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if existingReq != nil {
		return fmt.Errorf("request %s already exists in collation", id)
	}

	// Create the request
	request := TransportRequest{
		ID:                 id,
		ItemToSend:         itemToSend,
		Source:             source,
		Destination:        destination,
		Priority:           priority,
		LastDateOfDespatch: lastDateOfDespatch,
		Status:             status,
		VehiclesRequired:   vehiclesRequired,
		SubmittedBy:        submittedBy,
		CollatedBy:         mspID,
		CollatedAt:         time.Now().Format(time.RFC3339),
	}

	requestJSON, err := json.Marshal(request)
	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(request.ID, requestJSON)
}

// GetRequest retrieves a collated request by ID
func (c *CollateRequestsContract) GetRequest(ctx contractapi.TransactionContextInterface, id string) (*TransportRequest, error) {
	requestJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return nil, fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if requestJSON == nil {
		return nil, fmt.Errorf("request %s does not exist", id)
	}

	var request TransportRequest
	err = json.Unmarshal(requestJSON, &request)
	if err != nil {
		return nil, err
	}

	return &request, nil
}

// GetAllCollatedRequests returns all collated requests
func (c *CollateRequestsContract) GetAllCollatedRequests(ctx contractapi.TransactionContextInterface) ([]*TransportRequest, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var requests []*TransportRequest
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var request TransportRequest
		err = json.Unmarshal(queryResponse.Value, &request)
		if err != nil {
			// Skip if it's not a TransportRequest (could be a summary)
			continue
		}

		// Only include if it has the expected fields
		if request.ID != "" && request.Status != "" {
			requests = append(requests, &request)
		}
	}

	return requests, nil
}

// GetRequestsByStatus returns all collated requests with a specific status
func (c *CollateRequestsContract) GetRequestsByStatus(ctx contractapi.TransactionContextInterface, status string) ([]*TransportRequest, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var requests []*TransportRequest
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var request TransportRequest
		err = json.Unmarshal(queryResponse.Value, &request)
		if err != nil {
			continue
		}

		if request.Status == status && request.ID != "" {
			requests = append(requests, &request)
		}
	}

	return requests, nil
}

// GetPendingRequests returns all collated requests with PENDING status
func (c *CollateRequestsContract) GetPendingRequests(ctx contractapi.TransactionContextInterface) ([]*TransportRequest, error) {
	return c.GetRequestsByStatus(ctx, "PENDING")
}

// GetInTransitRequests returns all collated requests with IN_TRANSIT status
func (c *CollateRequestsContract) GetInTransitRequests(ctx contractapi.TransactionContextInterface) ([]*TransportRequest, error) {
	return c.GetRequestsByStatus(ctx, "IN_TRANSIT")
}

// GetRequestsBySubmitter returns all requests submitted by a specific organization
func (c *CollateRequestsContract) GetRequestsBySubmitter(ctx contractapi.TransactionContextInterface, submitter string) ([]*TransportRequest, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var requests []*TransportRequest
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var request TransportRequest
		err = json.Unmarshal(queryResponse.Value, &request)
		if err != nil {
			continue
		}

		if request.SubmittedBy == submitter && request.ID != "" {
			requests = append(requests, &request)
		}
	}

	return requests, nil
}

// GetRequestsByPriority returns all requests with a specific priority
func (c *CollateRequestsContract) GetRequestsByPriority(ctx contractapi.TransactionContextInterface, priority string) ([]*TransportRequest, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var requests []*TransportRequest
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var request TransportRequest
		err = json.Unmarshal(queryResponse.Value, &request)
		if err != nil {
			continue
		}

		if request.Priority == priority && request.ID != "" {
			requests = append(requests, &request)
		}
	}

	return requests, nil
}

// GetCollationSummary retrieves a collation summary by ID
func (c *CollateRequestsContract) GetCollationSummary(ctx contractapi.TransactionContextInterface, id string) (*CollatedSummary, error) {
	summaryJSON, err := ctx.GetStub().GetState(id)
	if err != nil {
		return nil, fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if summaryJSON == nil {
		return nil, fmt.Errorf("summary %s does not exist", id)
	}

	var summary CollatedSummary
	err = json.Unmarshal(summaryJSON, &summary)
	if err != nil {
		return nil, err
	}

	return &summary, nil
}

func main() {
	chaincode, err := contractapi.NewChaincode(&CollateRequestsContract{})
	if err != nil {
		log.Panicf("Error creating collate-requests chaincode: %v", err)
	}

	if err := chaincode.Start(); err != nil {
		log.Panicf("Error starting collate-requests chaincode: %v", err)
	}
}
