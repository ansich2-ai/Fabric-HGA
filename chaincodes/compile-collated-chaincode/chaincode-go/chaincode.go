package main

import (
	"encoding/json"
	"fmt"
	"log"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

// CompileCollatedContract implements the chaincode for compiling collated requests
type CompileCollatedContract struct {
	contractapi.Contract
}

// TransportRequest represents a transportation request
type TransportRequest struct {
	ID                 string `json:"id"`
	ItemToSend         string `json:"itemToSend"`
	Source             string `json:"source"`
	Destination        string `json:"destination"`
	Priority           string `json:"priority"`
	LastDateOfDespatch string `json:"lastDateOfDespatch"`
	Status             string `json:"status"`
	VehiclesRequired   string `json:"vehiclesRequired"`
	SubmittedBy        string `json:"submittedBy"`
	CollatedBy         string `json:"collatedBy"`
	CollatedAt         string `json:"collatedAt"`
}

// InputFile represents a compiled input file of all collated requests
type InputFile struct {
	InputFileID    string              `json:"inputFileId"`
	TotalRequests  int                 `json:"totalRequests"`
	PendingCount   int                 `json:"pendingCount"`
	InTransitCount int                 `json:"inTransitCount"`
	Requests       []*TransportRequest `json:"requests"`
	BySubmitter    map[string]int      `json:"bySubmitter"`   // Count by Org1/Org2/Org3
	ByPriority     map[string]int      `json:"byPriority"`    // Count by High/Medium/Low
	ByStatus       map[string]int      `json:"byStatus"`      // Count by status
	TotalVehicles  int                 `json:"totalVehicles"` // Total vehicles required
	CompiledBy     string              `json:"compiledBy"`
	CompiledAt     string              `json:"compiledAt"`
}

// CompileCollatedRequests allows Org4 to compile all collated requests into a single report
func (c *CompileCollatedContract) CompileCollatedRequests(ctx contractapi.TransactionContextInterface, reportID string, requests []byte) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org4MSP to compile reports
	if mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to compile reports. Only Org4MSP can perform compilation operations", mspID)
	}

	// Parse the requests array
	var requestList []*TransportRequest
	err = json.Unmarshal(requests, &requestList)
	if err != nil {
		return fmt.Errorf("failed to parse requests: %s", err.Error())
	}

	// Check if report already exists
	existingReport, err := ctx.GetStub().GetState(reportID)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if existingReport != nil {
		return fmt.Errorf("report %s already exists", reportID)
	}

	// Initialize counters and maps
	pendingCount := 0
	inTransitCount := 0
	bySubmitter := make(map[string]int)
	byPriority := make(map[string]int)
	byStatus := make(map[string]int)
	totalVehicles := 0

	// Process each request and compile statistics
	for _, req := range requestList {
		// Count by status
		byStatus[req.Status]++
		if req.Status == "PENDING" {
			pendingCount++
		} else if req.Status == "IN_TRANSIT" {
			inTransitCount++
		}

		// Count by submitter
		bySubmitter[req.SubmittedBy]++

		// Count by priority
		byPriority[req.Priority]++

		// Calculate total vehicles required
		var vehicles int
		fmt.Sscanf(req.VehiclesRequired, "%d", &vehicles)
		totalVehicles += vehicles
	}

	// Create input file
	inputFile := InputFile{
		InputFileID:    reportID,
		TotalRequests:  len(requestList),
		PendingCount:   pendingCount,
		InTransitCount: inTransitCount,
		Requests:       requestList,
		BySubmitter:    bySubmitter,
		ByPriority:     byPriority,
		ByStatus:       byStatus,
		TotalVehicles:  totalVehicles,
		CompiledBy:     mspID,
		CompiledAt:     time.Now().Format(time.RFC3339),
	}

	inputFileJSON, err := json.Marshal(inputFile)
	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(reportID, inputFileJSON)
}

// UpdateCompiledReport allows Org4 to update an existing compiled report with new requests
func (c *CompileCollatedContract) UpdateCompiledReport(ctx contractapi.TransactionContextInterface, reportID string, additionalRequests []byte) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org4MSP to update reports
	if mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to update reports. Only Org4MSP can perform this operation", mspID)
	}

	// Get existing input file
	inputFileJSON, err := ctx.GetStub().GetState(reportID)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if inputFileJSON == nil {
		return fmt.Errorf("input file %s does not exist", reportID)
	}

	var inputFile InputFile
	err = json.Unmarshal(inputFileJSON, &inputFile)
	if err != nil {
		return err
	}

	// Parse additional requests
	var newRequests []*TransportRequest
	err = json.Unmarshal(additionalRequests, &newRequests)
	if err != nil {
		return fmt.Errorf("failed to parse additional requests: %s", err.Error())
	}

	// Add new requests and update statistics
	for _, req := range newRequests {
		// Add to requests list
		inputFile.Requests = append(inputFile.Requests, req)

		// Update counts
		inputFile.TotalRequests++
		inputFile.ByStatus[req.Status]++

		if req.Status == "PENDING" {
			inputFile.PendingCount++
		} else if req.Status == "IN_TRANSIT" {
			inputFile.InTransitCount++
		}

		inputFile.BySubmitter[req.SubmittedBy]++
		inputFile.ByPriority[req.Priority]++

		// Update total vehicles
		var vehicles int
		fmt.Sscanf(req.VehiclesRequired, "%d", &vehicles)
		inputFile.TotalVehicles += vehicles
	}

	// Update compilation timestamp
	inputFile.CompiledAt = time.Now().Format(time.RFC3339)

	updatedInputFileJSON, err := json.Marshal(inputFile)
	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(reportID, updatedInputFileJSON)
}

// GetCompiledReport retrieves an input file by ID
func (c *CompileCollatedContract) GetCompiledReport(ctx contractapi.TransactionContextInterface, reportID string) (*InputFile, error) {
	inputFileJSON, err := ctx.GetStub().GetState(reportID)
	if err != nil {
		return nil, fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if inputFileJSON == nil {
		return nil, fmt.Errorf("input file %s does not exist", reportID)
	}

	var inputFile InputFile
	err = json.Unmarshal(inputFileJSON, &inputFile)
	if err != nil {
		return nil, err
	}

	return &inputFile, nil
}

// GetCompiledReportSummary retrieves a summary of the input file (without full request list)
func (c *CompileCollatedContract) GetCompiledReportSummary(ctx contractapi.TransactionContextInterface, reportID string) (string, error) {
	inputFileJSON, err := ctx.GetStub().GetState(reportID)
	if err != nil {
		return "", fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if inputFileJSON == nil {
		return "", fmt.Errorf("input file %s does not exist", reportID)
	}

	var inputFile InputFile
	err = json.Unmarshal(inputFileJSON, &inputFile)
	if err != nil {
		return "", err
	}

	// Create summary without the full request list
	summary := map[string]interface{}{
		"inputFileId":    inputFile.InputFileID,
		"totalRequests":  inputFile.TotalRequests,
		"pendingCount":   inputFile.PendingCount,
		"inTransitCount": inputFile.InTransitCount,
		"bySubmitter":    inputFile.BySubmitter,
		"byPriority":     inputFile.ByPriority,
		"byStatus":       inputFile.ByStatus,
		"totalVehicles":  inputFile.TotalVehicles,
		"compiledBy":     inputFile.CompiledBy,
		"compiledAt":     inputFile.CompiledAt,
	}

	summaryJSON, err := json.Marshal(summary)
	if err != nil {
		return "", err
	}

	return string(summaryJSON), nil
}

// GetAllCompiledReports returns all input files
func (c *CompileCollatedContract) GetAllCompiledReports(ctx contractapi.TransactionContextInterface) ([]*InputFile, error) {
	resultsIterator, err := ctx.GetStub().GetStateByRange("", "")
	if err != nil {
		return nil, err
	}
	defer resultsIterator.Close()

	var inputFiles []*InputFile
	for resultsIterator.HasNext() {
		queryResponse, err := resultsIterator.Next()
		if err != nil {
			return nil, err
		}

		var inputFile InputFile
		err = json.Unmarshal(queryResponse.Value, &inputFile)
		if err != nil {
			continue
		}

		if inputFile.InputFileID != "" {
			inputFiles = append(inputFiles, &inputFile)
		}
	}

	return inputFiles, nil
}

// DeleteCompiledReport allows Org4 to delete a compiled report
func (c *CompileCollatedContract) DeleteCompiledReport(ctx contractapi.TransactionContextInterface, reportID string) error {

	// Get the MSP ID of the submitter
	mspID, err := ctx.GetClientIdentity().GetMSPID()
	if err != nil {
		return fmt.Errorf("failed to get MSP ID: %s", err.Error())
	}

	// Only allow Org4MSP to delete input files
	if mspID != "Org4MSP" {
		return fmt.Errorf("organization %s is not authorized to delete input files. Only Org4MSP can perform this operation", mspID)
	}

	// Check if input file exists
	inputFileJSON, err := ctx.GetStub().GetState(reportID)
	if err != nil {
		return fmt.Errorf("failed to read from world state: %s", err.Error())
	}
	if inputFileJSON == nil {
		return fmt.Errorf("input file %s does not exist", reportID)
	}

	return ctx.GetStub().DelState(reportID)
}

// GetRequestsFromReport retrieves only the requests list from an input file
func (c *CompileCollatedContract) GetRequestsFromReport(ctx contractapi.TransactionContextInterface, reportID string) ([]*TransportRequest, error) {
	inputFile, err := c.GetCompiledReport(ctx, reportID)
	if err != nil {
		return nil, err
	}

	return inputFile.Requests, nil
}

func main() {
	chaincode, err := contractapi.NewChaincode(&CompileCollatedContract{})
	if err != nil {
		log.Panicf("Error creating compile-collated chaincode: %v", err)
	}

	if err := chaincode.Start(); err != nil {
		log.Panicf("Error starting compile-collated chaincode: %v", err)
	}
}
